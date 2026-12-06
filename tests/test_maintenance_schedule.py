"""Scheduler helpers and config for the hosted maintenance pass."""

from datetime import datetime

import pytest
from pydantic import ValidationError

from basic_memory.config_models import BasicMemoryConfig
from basic_memory.maintenance import seconds_until_next


class TestSecondsUntilNext:
    def test_later_today(self):
        now = datetime(2026, 12, 6, 10, 0, 0)
        assert seconds_until_next("14:30", now) == 4.5 * 3600

    def test_earlier_means_tomorrow(self):
        now = datetime(2026, 12, 6, 10, 0, 0)
        assert seconds_until_next("04:00", now) == 18 * 3600

    def test_exact_now_means_tomorrow(self):
        now = datetime(2026, 12, 6, 4, 0, 0)
        assert seconds_until_next("04:00", now) == 24 * 3600


class TestConsolidationTimeConfig:
    def test_valid(self):
        assert BasicMemoryConfig(consolidation_time="04:30").consolidation_time == "04:30"

    def test_default_off(self):
        assert BasicMemoryConfig().consolidation_time is None

    def test_invalid_rejected(self):
        with pytest.raises(ValidationError):
            BasicMemoryConfig(consolidation_time="25:00")
        with pytest.raises(ValidationError):
            BasicMemoryConfig(consolidation_time="nightly")
