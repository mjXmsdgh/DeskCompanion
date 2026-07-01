import json
import subprocess
import time
import urllib.parse
import urllib.request
import winsound


class VoicevoxServerManager:
    """VOICEVOXサーバーのプロセス管理を担当するクラス"""

    def __init__(self, executable_path, url):
        self.executable_path = executable_path
        self.url = url
        self.process = None

    def start_server(self, timeout=30):
        """VOICEVOXサーバーをバックグラウンドで起動する"""
        print("VOICEVOXを起動しています...")
        self.process = subprocess.Popen(
            [self.executable_path, "--disable-gpu-sandbox"],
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


class VoicevoxApiClient:
    """VOICEVOXとのAPI通信を担当するクラス"""

    def __init__(self, url, speaker_id, speed_scale=1.0, pitch_scale=0.0, intonation_scale=1.0):
        self.url = url
        self.speaker_id = speaker_id
        self.speed_scale = speed_scale
        self.pitch_scale = pitch_scale
        self.intonation_scale = intonation_scale

    def generate_audio(self, text):
        """テキストを音声化し、音声波形データ（WAVバイナリ）を返す"""
        if not text:
            print("音声化するテキストが空です。")
            return None

        try:
            # 1. 音声クエリの作成
            params = urllib.parse.urlencode({"text": text, "speaker": self.speaker_id})
            query_url = f"{self.url}/audio_query?{params}"
            req_query = urllib.request.Request(query_url, method="POST")

            with urllib.request.urlopen(req_query) as res:
                audio_query = json.loads(res.read().decode("utf-8"))

            # 音声合成のパラメータを適用
            audio_query["speedScale"] = self.speed_scale
            audio_query["pitchScale"] = self.pitch_scale
            audio_query["intonationScale"] = self.intonation_scale

            # 2. 音声波形データの生成
            synthesis_params = urllib.parse.urlencode({"speaker": self.speaker_id})
            synthesis_url = f"{self.url}/synthesis?{synthesis_params}"
            synthesis_data = json.dumps(audio_query).encode("utf-8")
            req_synthesis = urllib.request.Request(
                synthesis_url,
                data=synthesis_data,
                headers={"Content-Type": "application/json"},
            )

            # 3. 音声データの取得
            with urllib.request.urlopen(req_synthesis) as res:
                return res.read()
        except Exception as e:
            print(f"音声合成エラー: {e}")
            return None


class AudioPlayer:
    """音声データの再生を担当するクラス"""

    def play(self, audio_data):
        """メモリ上の音声データ（WAV）を再生する"""
        if not audio_data:
            return
        try:
            winsound.PlaySound(audio_data, winsound.SND_MEMORY)
        except Exception as e:
            print(f"音声再生エラー: {e}")

