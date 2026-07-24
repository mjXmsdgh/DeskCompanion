import http.client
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
        self.conn = None
        self.last_query_latency = 0.0
        self.last_synthesis_latency = 0.0

    def _get_connection(self):
        """HTTPConnectionを取得または再作成する"""
        if self.conn is None:
            parsed_url = urllib.parse.urlparse(self.url)
            self.conn = http.client.HTTPConnection(parsed_url.netloc)
        return self.conn

    def close(self):
        """接続を終了する"""
        if self.conn:
            self.conn.close()
            self.conn = None

    def generate_audio(self, text):
        """テキストを音声化し、音声波形データ（WAVバイナリ）を返す"""
        if not text:
            print("音声化するテキストが空です。")
            return None

        self.last_query_latency = 0.0
        self.last_synthesis_latency = 0.0

        try:
            conn = self._get_connection()

            # 1. 音声クエリの作成
            t_query_start = time.time()
            params = urllib.parse.urlencode({"text": text, "speaker": self.speaker_id})
            query_path = f"/audio_query?{params}"

            conn.request("POST", query_path, headers={"Connection": "keep-alive"})
            res = conn.getresponse()
            audio_query = json.loads(res.read().decode("utf-8"))
            self.last_query_latency = time.time() - t_query_start

            # 音声合成のパラメータを適用
            audio_query["speedScale"] = self.speed_scale
            audio_query["pitchScale"] = self.pitch_scale
            audio_query["intonationScale"] = self.intonation_scale

            # 2. 音声波形データの生成
            t_synthesis_start = time.time()
            synthesis_params = urllib.parse.urlencode({"speaker": self.speaker_id})
            synthesis_path = f"/synthesis?{synthesis_params}"
            synthesis_data = json.dumps(audio_query).encode("utf-8")

            conn.request(
                "POST",
                synthesis_path,
                body=synthesis_data,
                headers={
                    "Content-Type": "application/json",
                    "Connection": "keep-alive",
                },
            )

            # 3. 音声データの取得
            res = conn.getresponse()
            audio_data = res.read()
            self.last_synthesis_latency = time.time() - t_synthesis_start
            return audio_data
        except Exception as e:
            print(f"音声合成エラー: {e}")
            # エラー発生時は接続に問題がある可能性があるので、一度閉じて次回再接続を促す
            self.close()
            return None

    def warmup(self):
        """最初の接続コストと音声合成の初期化を完了させるためのウォームアップ"""
        print("VOICEVOXをウォームアップしています...")
        try:
            self.generate_audio("。")
            # ウォームアップによる計測データをクリア
            self.last_query_latency = 0.0
            self.last_synthesis_latency = 0.0
            print("VOICEVOXのウォームアップが完了しました。")
        except Exception as e:
            print(f"VOICEVOXウォームアップエラー: {e}")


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

