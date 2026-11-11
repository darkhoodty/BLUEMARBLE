"""Run with: python main.py (or python main.py --solo for manual P1/P2 testing)."""
import argparse

def main():
    parser = argparse.ArgumentParser(description='LAN Blue Marble board game')
    parser.add_argument('--solo', action='store_true', help='run locally and control both P1 and P2')
    parser.add_argument('--tk', action='store_true', help='use the legacy Tkinter interface')
    parser.add_argument('--no-browser', action='store_true', help='print the local UI URL without opening it')
    parser.add_argument('--web-port', type=int, default=0, help='local UI port (default: automatic)')
    args = parser.parse_args()
    try:
        if args.tk:
            from game import run
            run(solo=args.solo)
        else:
            from web_app import run
            run(solo=args.solo, open_browser=not args.no_browser, port=args.web_port)
    except ImportError as exc:
        print(f'GUI module could not be imported: {exc}')
        print('Install Python with Tcl/Tk support. Check: python -m tkinter')
        raise SystemExit(1) from exc
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
