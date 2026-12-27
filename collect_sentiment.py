"""Collect daily market indicators without starting Flask."""

import argparse
from datetime import date

from akshare_client import AKShareClient
from market_repository import MarketRepository
from market_sentiment_service import MarketSentimentService


def collect(service, day=None):
    """Refresh a requested day or fill gaps in the latest 14 calendar days."""
    failed = False
    for indicator in service.INDICATORS:
        try:
            if day is None:
                results = service.fill_gaps(indicator)
            else:
                results = {day: service.refresh(indicator, day)}
            for current, status in results.items():
                print(current, indicator, status, flush=True)
                if status in ("failed", "incomplete"):
                    failed = True
        except Exception as error:
            print(indicator, error, flush=True)
            failed = True
    return int(failed)


def main():
    """Use the web app's database configured by DATABASE_URL."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, help="Refresh both indicators for YYYY-MM-DD")
    args = parser.parse_args()
    service = MarketSentimentService(AKShareClient(), MarketRepository(None))
    if args.date and args.date > service.target_date():
        parser.error("Choose a date through " + service.target_date().isoformat() + ".")
    return collect(service, args.date)


if __name__ == "__main__":
    raise SystemExit(main())
