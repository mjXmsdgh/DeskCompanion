import configparser
import msvcrt
import os
from ollama_client import OllamaServerManager, OllamaApiClient
from voicevox_client import VoicevoxServerManager, VoicevoxApiClient, AudioPlayer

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
        "model_name": "mygemma",
        "ollama_think": config.getboolean("OLLAMA", "THINK", fallback=False),
        "speaker_id": config.getint("VOICEVOX", "SPEAKER_ID", fallback=1),
        "speed_scale": config.getfloat("VOICEVOX", "SPEED_SCALE", fallback=1.0),
        "pitch_scale": config.getfloat("VOICEVOX", "PITCH_SCALE", fallback=0.0),
        "intonation_scale": config.getfloat("VOICEVOX", "INTONATION_SCALE", fallback=1.0),
    }

# ==========================================
# 2. 生成・音声合成処理の責任 (Business Logic)
# ==========================================
def generate_and_speak(prompt: str, ollama: OllamaApiClient, voicevox_api: VoicevoxApiClient, player: AudioPlayer):
    """入力プロンプトからテキストを生成し、順次音声合成を実行するパイプライン"""
    print("Ollamaにリクエスト中...")
    print("Gemmaの出力: ", end="", flush=True)

    for sentence in ollama.generate_text_stream(prompt):
        if sentence:
            audio_data = voicevox_api.generate_audio(sentence)
            if audio_data:
                print(f"音声再生中: {sentence}")
                player.play(audio_data)

# ==========================================
# 3. ユーザー対話の責任 (User Interface)
# ==========================================
def run_interaction_loop(ollama: OllamaApiClient, voicevox_api: VoicevoxApiClient, player: AudioPlayer):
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
            generate_and_speak(prompt, ollama, voicevox_api, player)
            
            print("\n[Enter]キーで入力開始 / [Esc]キーで終了")

# ==========================================
# 4. 全体制御の責任 (Orchestration)
# ==========================================
def main():
    cfg = load_config()

    # 各クライアントのインスタンス化
    ollama_server = OllamaServerManager(
        executable_path=cfg["ollama_path"],
        url=cfg["ollama_url"]
    )
    ollama_client = OllamaApiClient(
        url=cfg["ollama_url"], 
        model_name=cfg["model_name"],
        think=cfg["ollama_think"]
    )
    voicevox_server = VoicevoxServerManager(
        executable_path=cfg["voicevox_path"],
        url=cfg["voicevox_url"]
    )
    voicevox_api = VoicevoxApiClient(
        url=cfg["voicevox_url"],
        speaker_id=cfg["speaker_id"],
        speed_scale=cfg["speed_scale"],
        pitch_scale=cfg["pitch_scale"],
        intonation_scale=cfg["intonation_scale"]
    )
    player = AudioPlayer()

    # 両方のサーバーを起動
    ollama_server.start_server()
    voicevox_server.start_server()

    try:
        run_interaction_loop(ollama_client, voicevox_api, player)
    finally:
        # どちらかでエラーが起きても、両方のサーバーを確実に終了する
        voicevox_server.close_server()
        ollama_server.close_server()
        voicevox_api.close()

if __name__ == "__main__":
    main()

