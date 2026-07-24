import json
import re
import subprocess
import time
import urllib.request


class OllamaServerManager:
    """Ollamaのプロセス管理を担当するクラス"""

    def __init__(self, executable_path, url):
        self.executable_path = executable_path
        # 起動確認用のエンドポイント（ルートURL）
        self.check_url = url.replace("/api/generate", "/")
        self.process = None

    def start_server(self, timeout=30):
        """Ollamaサーバーをバックグラウンドで起動する"""
        print("Ollamaサーバーを起動しています...")
        # ollama serve コマンドでサーバーとして起動
        self.process = subprocess.Popen(
            [self.executable_path, "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        start_time = time.time()

        while time.time() - start_time < timeout:
            try:
                # 接続できるか测试
                with urllib.request.urlopen(self.check_url, timeout=1):
                    print("Ollamaサーバーの起動を確認しました。")
                    return
            except Exception:
                time.sleep(1)

        print("警告: Ollamaサーバーの起動確認がタイムアウトしました。")

    def close_server(self):
        """Ollamaサーバーを終了する"""
        if not self.process:
            return

        print("Ollamaサーバーを終了しています...")
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
        print("Ollamaプロセスが正常に終了しました。")


class OllamaApiClient:
    """OllamaとのAPI通信を担当するクラス"""

    def __init__(self, url, model_name, think=False):
        self.url = url
        self.model_name = model_name
        self.think = think
        self.last_ttft = 0.0

    def generate_text(self, prompt):
        """プロンプトを送信し、生成されたテキストを返す"""
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": True,
            "think": self.think,
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.url, data=data, headers={"Content-Type": "application/json"}
        )

        try:
            full_response = []
            with urllib.request.urlopen(req) as res:
                for line in res:
                    if line:
                        response_json = json.loads(line.decode("utf-8"))
                        text_chunk = response_json.get("response", "")
                        print(text_chunk, end="", flush=True)
                        full_response.append(text_chunk)
            print()  # 最後に改行
            return "".join(full_response).strip()
        except Exception as e:
            print(f"\nOllama通信エラー: {e}")
            return ""

    def generate_text_stream(self, prompt):
        """プロンプトを送信し、生成されたテキストを『文』単位でyieldする"""
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": True,
            "think": self.think,
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.url, data=data, headers={"Content-Type": "application/json"}
        )

        self.last_ttft = 0.0
        t_start = time.time()
        first_chunk_received = False

        try:
            buffer = ""
            with urllib.request.urlopen(req) as res:
                for line in res:
                    if line:
                        if not first_chunk_received:
                            self.last_ttft = time.time() - t_start
                            first_chunk_received = True
                        response_json = json.loads(line.decode("utf-8"))
                        text_chunk = response_json.get("response", "")
                        print(text_chunk, end="", flush=True)
                        buffer += text_chunk

                        # 肯定の後方参照を使って、句読点（。、！、？）や改行文字の直後で分割
                        sentences = re.split(r'(?<=[。！？\n])', buffer)
                        if len(sentences) > 1:
                            for sentence in sentences[:-1]:
                                s = sentence.strip()
                                if s:
                                    yield s
                            buffer = sentences[-1]

            # 残りのバッファがあれば yield
            if buffer.strip():
                yield buffer.strip()
            print()  # 最後に改行
        except Exception as e:
            print(f"\nOllama通信エラー: {e}")

    def warmup(self):
        """モデルをメモリにロードするためのダミリクエストを送信する"""
        print("Ollamaモデルをロードしています（ウォームアップ）...")
        payload = {
            "model": self.model_name,
            "prompt": "",
            "stream": False
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.url, data=data, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                res.read()
            print("Ollamaモデルのロードが完了しました。")
        except Exception as e:
            print(f"Ollamaウォームアップエラー: {e}")
