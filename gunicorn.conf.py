import os

bind = f"0.0.0.0:{os.environ.get('PORT', '5000')}"
worker_class = "gthread"
workers = 1
threads = 64
timeout = 120
keepalive = 5


def post_fork(server, worker):
    """รับประกันว่า Background Thread ของ AI Bot & Round Timer จะทำงานใน Worker PID จริงหลัง fork เสมอ"""
    try:
        import app as game_app
        if hasattr(game_app, "ensure_bot_background_loop"):
            game_app.ensure_bot_background_loop()
    except Exception as e:
        print(f"[gunicorn.post_fork] ensure_bot_background_loop warning: {e}")
