import configparser
import os
from ollama_client import OllamaClient
from voicevox_client import VoicevoxClient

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
        # 1. Ollamaからテキストを取得し、文ごとに順次音声合成に引き渡す
        print("Ollamaにリクエスト中...")
        prompt = "「こんにちは」と1文で短く挨拶してください。"
        print("Gemmaの出力: ", end="", flush=True)

        for sentence in ollama.generate_text_stream(prompt):
            if sentence:
                voicevox.synthesize_speech(sentence)

    finally:
        # どちらかでエラーが起きても、両方のサーバーを確実に終了する
        voicevox.close_server()
        ollama.close_server()
