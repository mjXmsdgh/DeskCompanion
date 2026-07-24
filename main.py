import argparse
import configparser
import json
import msvcrt
import os
import time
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
# Performance Logging Helper
# ==========================================
class PerformanceLogger:
    """パフォーマンスメトリクスを計測・保存するクラス"""
    def __init__(self, enabled=False, filepath="perf_metrics.json"):
        self.enabled = enabled
        self.filepath = filepath
        self.records = []
        self.current_session = None

    def start_session(self, prompt: str):
        if not self.enabled:
            return
        self.current_session = {
            "prompt": prompt,
            "start_time": time.time(),
            "ollama_first_token_latency": None,
            "sentences": []
        }

    def record_first_token(self, ttft: float):
        if not self.enabled or not self.current_session:
            return
        self.current_session["ollama_first_token_latency"] = ttft

    def add_sentence_metrics(self, sentence_index: int, text: str, t_gen: float, t_query: float, t_synthesis: float, t_play: float):
        if not self.enabled or not self.current_session:
            return
        self.current_session["sentences"].append({
            "index": sentence_index,
            "text": text,
            "generation_latency": t_gen,
            "voicevox_query_latency": t_query,
            "voicevox_synthesis_latency": t_synthesis,
            "play_duration": t_play
        })

    def end_session(self):
        if not self.enabled or not self.current_session:
            return
        self.current_session["total_duration"] = time.time() - self.current_session["start_time"]
        self.records.append(self.current_session)
        self.current_session = None
        self.save()

    def save(self):
        if not self.enabled:
            return
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.records, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"\nパフォーマンスログ保存エラー: {e}")

# ==========================================
# 2. 生成・音声合成処理の責任 (Business Logic)
# ==========================================
def generate_and_speak(prompt: str, ollama: OllamaApiClient, voicevox_api: VoicevoxApiClient, player: AudioPlayer, perf_logger: PerformanceLogger):
    """入力プロンプトからテキストを生成し、順次音声合成を実行するパイプライン"""
    if perf_logger:
        perf_logger.start_session(prompt)

    print("Ollamaにリクエスト中...")
    print("Gemmaの出力: ", end="", flush=True)

    sentence_idx = 0
    t_prev = time.time()

    for sentence in ollama.generate_text_stream(prompt):
        if sentence:
            sentence_idx += 1
            t_now = time.time()
            t_gen = t_now - t_prev

            # VOICEVOX 音声合成
            audio_data = voicevox_api.generate_audio(sentence)
            t_query = voicevox_api.last_query_latency
            t_synthesis = voicevox_api.last_synthesis_latency

            # 音声再生
            t_play_start = time.time()
            if audio_data:
                print(f"音声再生中: {sentence}")
                player.play(audio_data)
            t_play_end = time.time()
            t_play = t_play_end - t_play_start

            if perf_logger:
                if sentence_idx == 1:
                    perf_logger.record_first_token(ollama.last_ttft)
                perf_logger.add_sentence_metrics(
                    sentence_index=sentence_idx,
                    text=sentence,
                    t_gen=t_gen,
                    t_query=t_query,
                    t_synthesis=t_synthesis,
                    t_play=t_play
                )
            t_prev = time.time()

    if perf_logger:
        perf_logger.end_session()

# ==========================================
# 3. ユーザー対話の責任 (User Interface)
# ==========================================
def run_interaction_loop(ollama: OllamaApiClient, voicevox_api: VoicevoxApiClient, player: AudioPlayer, perf_logger: PerformanceLogger):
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
            generate_and_speak(prompt, ollama, voicevox_api, player, perf_logger)
            
            print("\n[Enter]キーで入力開始 / [Esc]キーで終了")

# ==========================================
# 4. 全体制御の責任 (Orchestration)
# ==========================================
def main():
    # コマンドライン引数の解析
    parser = argparse.ArgumentParser(description="DeskCompanion")
    parser.add_argument(
        "--perf-log",
        nargs="?",
        const="perf_metrics.json",
        default=None,
        help="パフォーマンス測定結果をJSONファイルに保存します（デフォルト: 保存しない、引数のみ指定時は perf_metrics.json に保存）"
    )
    args = parser.parse_args()

    # パフォーマンスロガーの初期化
    perf_logger = PerformanceLogger(
        enabled=(args.perf_log is not None),
        filepath=args.perf_log if args.perf_log else "perf_metrics.json"
    )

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

    # ウォームアップを実行
    ollama_client.warmup()
    voicevox_api.warmup()

    try:
        run_interaction_loop(ollama_client, voicevox_api, player, perf_logger)
    finally:
        # どちらかでエラーが起きても、両方のサーバーを確実に終了する
        voicevox_server.close_server()
        ollama_server.close_server()
        voicevox_api.close()

if __name__ == "__main__":
    main()

