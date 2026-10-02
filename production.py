"""Start the membership application behind the hosting provider's HTTPS proxy."""
import os
from pathlib import Path
from urllib.parse import urlsplit


def main():
    address = os.environ.get('READY2CARE_URL', '')
    url = urlsplit(address)
    if (url.scheme != 'https' or not url.hostname or url.username or url.password
            or url.query or url.fragment or url.path not in ('', '/')
            or url.hostname in ('localhost', '127.0.0.1', '::1')):
        raise SystemExit('Set READY2CARE_URL to the public HTTPS website address.')
    database = os.environ.get('READY2CARE_DB', '')
    if not database or not Path(database).is_absolute():
        raise SystemExit('Set READY2CARE_DB to an absolute private persistent-storage path.')
    root = Path(__file__).resolve().parent
    if Path(database).resolve().is_relative_to(root):
        raise SystemExit('The account database must be outside the website source folder.')
    try:
        port = int(os.environ.get('PORT', '10000'))
    except ValueError:
        raise SystemExit('PORT must be a number from 1 to 65535.')
    if not 1 <= port <= 65535:
        raise SystemExit('PORT must be a number from 1 to 65535.')
    # Require the production server; never fall back to the preview server.
    from waitress import serve
    import server
    server.initialize()
    serve(server.application, host='0.0.0.0', port=port, threads=4,
          max_request_body_size=1000000)


if __name__ == '__main__':
    main()
