import configparser
import msvcrt
import os
from ollama_client import OllamaClient
from voicevox_client import VoicevoxClient

# ==========================================
# 1. 設定管理の責任 (Configuration)
# ==========================================
def load_config():
    config = configparser.ConfigParser()
    
    # スクリプトと同じフォルダにある config.ini の絶対パスを計算して読み込む
    base_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(base_dir, "config.ini")
    config.read(config_path, encoding="utf-8")
    
    print(config_path)
    
    return {
        "ollama_path": config.get("PATHS", "OLLAMA_PATH", fallback="ollama"),
        "voicevox_path": config.get("PATHS", "VOICEVOX_PATH", fallback=r"my\path\VOICEVOX\VOICEVOX.exe"),
        "ollama_url": "http://localhost:11434/api/generate",
        "voicevox_url": "http://localhost:50021",
        "model_name": "gemma4:e2b",
        "speaker_id": 1
    }

# ==========================================
# 2. 生成・音声合成処理の責任 (Business Logic)
# ==========================================
def generate_and_speak(prompt: str, ollama: OllamaClient, voicevox: VoicevoxClient):
    """入力プロンプトからテキストを生成し、順次音声合成を実行するパイプライン"""
    print("Ollamaにリクエスト中...")
    print("Gemmaの出力: ", end="", flush=True)

    for sentence in ollama.generate_text_stream(prompt):
        if sentence:
            voicevox.synthesize_speech(sentence)

# ==========================================
# 3. ユーザー対話の責任 (User Interface)
# ==========================================
def run_interaction_loop(ollama: OllamaClient, voicevox: VoicevoxClient):
    """キー入力を監視し、プロンプトの入力受付と処理のトリガーを行うUIループ"""
    print("\n=== 操作方法 ===")
    print(" [Enter] キー: プロンプト入力開始")
    print(" [Esc] キー: サーバーを終了してプログラムを抜ける")
    print("================")

    while True:
        # キー入力を1文字待機
        ch = msvcrt.getch()
        
        # Esc キー (ASCIIコード 27 / 0x1b)
        if ch == b'\x1b':
            print("\nEscキーが押されました。終了します。")
            break
            
        # Enter キー (ASCIIコード 13 / 0x0d)
        elif ch == b'\r':
            prompt = input("\nプロンプトを入力してください: ").strip()
            if not prompt:
                print("プロンプトが空です。再度選択してください。")
                continue
            
            # 生成・音声合成処理の実行
            generate_and_speak(prompt, ollama, voicevox)
            
            print("\n[Enter]キーで入力開始 / [Esc]キーで終了")

# ==========================================
# 4. 全体制御の責任 (Orchestration)
# ==========================================
def main():
    cfg = load_config()

    # 各クライアントのインスタンス化
    ollama = OllamaClient(
        url=cfg["ollama_url"], 
        model_name=cfg["model_name"], 
        executable_path=cfg["ollama_path"]
    )
    voicevox = VoicevoxClient(
        url=cfg["voicevox_url"], 
        speaker_id=cfg["speaker_id"], 
        executable_path=cfg["voicevox_path"]
    )

    # 両方のサーバーを起動
    ollama.start_server()
    voicevox.start_server()

    try:
        run_interaction_loop(ollama, voicevox)
    finally:
        # どちらかでエラーが起きても、両方のサーバーを確実に終了する
        voicevox.close_server()
        ollama.close_server()

if __name__ == "__main__":
    main()

