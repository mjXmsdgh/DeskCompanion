import configparser
import json
import subprocess
import time
import urllib.parse
import urllib.request
import os


# --- 設定ファイルの読み込み ---
config = configparser.ConfigParser()

# スクリプトと同じフォルダにある config.ini の絶対パスを計算して読み込む
base_dir = os.path.dirname(os.path.abspath(__file__))
config_path = os.path.join(base_dir, "config.ini")
config.read(config_path, encoding="utf-8")

print(config_path)

# 読み込めなかった場合のデフォルト値を設定しつつ値を取得
OLLAMA_PATH = config.get("PATHS", "OLLAMA_PATH", fallback="ollama")
VOICEVOX_PATH = config.get(
    "PATHS", "VOICEVOX_PATH", fallback=r"my\path\VOICEVOX\VOICEVOX.exe"
)

# 設定
OLLAMA_URL = "http://localhost:11434/api/generate"
VOICEVOX_URL = "http://localhost:50021"
MODEL_NAME = "gemma4:e2b"
SPEAKER_ID = 1

class OllamaClient:
    """Ollama（LLM）のプロセス管理および通信を担当するクラス"""

    def __init__(self, url, model_name, executable_path):
        self.url = url
        self.model_name = model_name
        self.executable_path = executable_path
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
        
        # 起動確認用のエンドポイント（ルートURL）
        root_url = self.url.replace("/api/generate", "/")
        start_time = time.time()

        while time.time() - start_time < timeout:
            try:
                # 接続できるかテスト
                with urllib.request.urlopen(root_url, timeout=1):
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

    def generate_text(self, prompt):
        """プロンプトを送信し、生成されたテキストを返す"""
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.url, data=data, headers={"Content-Type": "application/json"}
        )

        try:
            with urllib.request.urlopen(req) as res:
                response_json = json.loads(res.read().decode("utf-8"))
                return response_json.get("response", "").strip()
        except Exception as e:
            print(f"Ollama通信エラー: {e}")
            return ""


class VoicevoxClient:
    """VOICEVOX（音声合成）のプロセス管理および通信を担当するクラス"""

    def __init__(self, url, speaker_id, executable_path):
        self.url = url
        self.speaker_id = speaker_id
        self.executable_path = executable_path
        self.process = None

    def start_server(self, timeout=30):
        """VOICEVOXサーバーをバックグラウンドで起動する"""
        print("VOICEVOXを起動しています...")
        self.process = subprocess.Popen(
            [self.executable_path,"--disable-gpu-sandbox"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # 起動確認用のエンドポイント（versionを取得してみる）
        version_url = f"{self.url}/version"
        start_time = time.time()

        while time.time() - start_time < timeout:
            try:
                with urllib.request.urlopen(version_url, timeout=1):
                    print("VOICEVOXサーバーの起動を確認しました。")
                    return
            except Exception:
                time.sleep(1)

        print("警告: VOICEVOXサーバーの起動確認がタイムアウトしました。")
       

    def close_server(self):
        """VOICEVOXサーバーを安全に終了する"""
        if not self.process:
            return

        print("VOICEVOXを終了しています...")
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
        print("VOICEVOXプロセスが正常に終了しました。")

    def synthesize_speech(self, text, output_filename="output.wav"):
        """テキストを音声化してファイルに保存する"""
        if not text:
            print("音声化するテキストが空です。")
            return

        # 1. 音声クエリの作成
        params = urllib.parse.urlencode({"text": text, "speaker": self.speaker_id})
        query_url = f"{self.url}/audio_query?{params}"
        req_query = urllib.request.Request(query_url, method="POST")

        with urllib.request.urlopen(req_query) as res:
            audio_query = json.loads(res.read().decode("utf-8"))

        # 2. 音声波形データの生成
        synthesis_params = urllib.parse.urlencode({"speaker": self.speaker_id})
        synthesis_url = f"{self.url}/synthesis?{synthesis_params}"
        synthesis_data = json.dumps(audio_query).encode("utf-8")
        req_synthesis = urllib.request.Request(
            synthesis_url,
            data=synthesis_data,
            headers={"Content-Type": "application/json"},
        )

        # 3. 音声ファイルの保存
        with urllib.request.urlopen(req_synthesis) as res:
            with open(output_filename, "wb") as f:
                f.write(res.read())
        print(f"音声ファイルを保存しました: {output_filename}")


# --- メイン処理（オーケストレーション） ---
if __name__ == "__main__":

    # 各クライアントのインスタンス化
    ollama = OllamaClient(
        url=OLLAMA_URL, model_name=MODEL_NAME, executable_path=OLLAMA_PATH
    )
    voicevox = VoicevoxClient(
        url=VOICEVOX_URL, speaker_id=SPEAKER_ID, executable_path=VOICEVOX_PATH
    )

    # 両方のサーバーを起動
    ollama.start_server()
    voicevox.start_server()

    try:
        
        # 1. Ollamaからテキストを取得
        print("Ollamaにリクエスト中...")
        prompt = "「こんにちは」と1文で短く挨拶してください。"
        text_to_speak = ollama.generate_text(prompt)
        print(f"Gemmaの出力: {text_to_speak}")

        # 2. VOICEVOXで音声合成
        if text_to_speak:
            print("VOICEVOXで音声合成中...")
            voicevox.synthesize_speech(text_to_speak)
        

    finally:
        # どちらかでエラーが起きても、両方のサーバーを確実に終了する
        voicevox.close_server()
        ollama.close_server()

    voicevox.close_server()
    ollama.close_server()

