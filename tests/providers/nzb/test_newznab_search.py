# coding=utf-8
"""Exercise Newznab id and query searches with the real response parser."""

from types import SimpleNamespace

from medusa.providers.nzb.newznab import NewznabProvider

import pytest


CAPS = (
    '<?xml version="1.0" encoding="UTF-8"?><caps><searching>'
    '<search available="yes" supportedParams="q"/>'
    '<tv-search available="yes" supportedParams="{params}"/>'
    '</searching><categories><category id="5000" name="TV"/></categories></caps>'
)
RSS = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<rss version="2.0" xmlns:newznab="http://www.newznab.com/DTD/2010/feeds/attributes/">'
    '<channel>{items}</channel></rss>'
)
ITEM = (
    '<item><title>{name}</title><pubDate>Sat, 12 Dec 2026 10:00:00 +0000</pubDate>'
    '<enclosure url="https://example.invalid/get/{name}" length="1000" type="application/x-nzb"/>'
    '<newznab:attr name="size" value="1000"/></item>'
)
BY_ID = 'Show.Name.S01E02.1080p.WEB.x264-ID'
BY_QUERY = 'Show.Name.S01E02.720p.HDTV.x264-QUERY'


@pytest.fixture
def search(monkeypatch, tvshow, create_tvepisode):
    """Search with canned responses, returning the found titles and the search requests sent."""
    def run(id_items, query_items, manual_search, params='q,tvdbid,season,ep',
            search_strings=None):
        provider = NewznabProvider('Example', url='https://example.invalid/', api_key='key')
        provider.series = tvshow
        responses = {
            'caps': CAPS.format(params=params),
            'tvsearch': RSS.format(items=''.join(ITEM.format(name=name) for name in id_items)),
            'search': RSS.format(items=''.join(ITEM.format(name=name) for name in query_items)),
        }
        requests = []

        def get(url, params=None, **kwargs):
            if params['t'] != 'caps':
                requests.append((params['t'], params.get('tvdbid'), params.get('q')))
            return SimpleNamespace(text=responses[params['t']])

        monkeypatch.setattr(provider.session, 'get', get)
        episode = create_tvepisode(tvshow, 1, 2, scene_season=1, scene_episode=2)
        results = provider.search(
            search_strings or {'Episode': ['Show Name S01E02']}, ep_obj=episode, manual_search=manual_search)
        return [result['title'] for result in results], requests

    return run


ID_REQUEST = ('tvsearch', 12, None)
QUERY_REQUEST = ('search', None, 'Show Name S01E02')


@pytest.mark.parametrize('id_items, query_items, manual_search, titles, requests', [
    pytest.param([BY_ID], [BY_QUERY], True, [BY_ID, BY_QUERY], [ID_REQUEST, QUERY_REQUEST],
                 id='manual-combines-results'),
    pytest.param([BY_ID], [], True, [BY_ID], [ID_REQUEST, QUERY_REQUEST],
                 id='manual-keeps-id-results-without-query-results'),
    pytest.param([], [BY_QUERY], True, [BY_QUERY], [ID_REQUEST, QUERY_REQUEST],
                 id='manual-without-id-results'),
    pytest.param([BY_ID], [BY_QUERY], False, [BY_ID], [ID_REQUEST],
                 id='automatic-only-searches-by-id'),
    pytest.param([], [BY_QUERY], False, [BY_QUERY], [ID_REQUEST, QUERY_REQUEST],
                 id='automatic-falls-back-to-query'),
])
def test_id_and_query_search(search, id_items, query_items, manual_search, titles, requests):
    assert search(id_items, query_items, manual_search) == (titles, requests)


@pytest.mark.parametrize('manual_search', [True, False])
@pytest.mark.parametrize('query_items', [[BY_QUERY], []])
def test_query_is_not_repeated_without_id_support(search, query_items, manual_search):
    assert search([], query_items, manual_search, params='q,season,ep') == (query_items, [QUERY_REQUEST])


@pytest.mark.parametrize('items', [[BY_QUERY], []])
def test_rss_is_requested_once(search, items):
    assert search([], items, False, search_strings={'RSS': ['']}) == (items, [('search', None, None)])
