"""Local internal CLI; no HTTP server and no location logging."""

import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psycopg
from location_query.postgres import open_reader
from location_query.geography import location_to_serving_cell
from location_query.service import assess_location, empty_response


def main():
    parser = argparse.ArgumentParser(description='Consult the active historical assessment (not a probability).')
    parser.add_argument('latitude', type=float)
    parser.add_argument('longitude', type=float)
    args = parser.parse_args()
    if location_to_serving_cell(args.latitude, args.longitude) is None:
        result = empty_response(None, 'INVALID_LOCATION')
    else:
        dsn = os.environ.get('RISK_READER_DATABASE_URL')
        if not dsn:
            parser.error('Configure RISK_READER_DATABASE_URL locally; owner credentials are not accepted.')
        try:
            with open_reader(dsn) as reader:
                result = assess_location(args.latitude, args.longitude, reader)
        except psycopg.Error as error:
            print(f'Database query failed: {type(error).__name__}, SQLSTATE={error.sqlstate}', file=sys.stderr)
            return 1
        except ValueError as error:
            print(str(error), file=sys.stderr)
            return 1
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
