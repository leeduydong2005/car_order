import argparse
import threading
import webbrowser
import uvicorn


def main():
    parser = argparse.ArgumentParser(description="Car Order · Website mô phỏng đặt xe")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--open", action="store_true", help="Mở trình duyệt khi khởi động")
    args = parser.parse_args()
    if args.open:
        timer = threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}"))
        timer.daemon = True
        timer.start()
    uvicorn.run("webapp.api:app", host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
