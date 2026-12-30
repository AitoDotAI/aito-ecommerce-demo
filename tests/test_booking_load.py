"""The loader's one safety: it never writes to a host that is not a local engine."""

import pytest

from booking_demo.load import require_local


@pytest.mark.parametrize("url", ["http://127.0.0.1:9031", "http://localhost:9031"])
def test_a_local_engine_is_accepted(url):
    require_local(url)


@pytest.mark.parametrize("url", ["https://shared.aito.ai", "http://10.0.0.5:9031", "http://127.0.0.1.evil.example:9031"])
def test_any_other_host_is_refused(url):
    with pytest.raises(SystemExit):
        require_local(url)
