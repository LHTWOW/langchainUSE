import os
import time
import requests
from pathlib import Path
from datetime import datetime

class DoubaoVideoGenerator:
    """豆包视频生成器（Seedance 1.5 Pro）"""

    def __init__(self, api_key=None, base_url=None):
        self.api_key = api_key or os.getenv("DOUBAO_API_KEY")
        self.base_url = base_url or os.getenv("DOUBAO_VIDEO_BASE_URL",
                                              "https://operator.las.cn-beijing.volces.com/api/v1")
        if not self.api_key:
            raise ValueError("请设置 DOUBAO_API_KEY")
        self.headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        self.models = {
            "1.5-pro": "doubao-seedance-1-5-pro-251215",
            "1.0-pro": "doubao-seedance-1-0-pro-250528",
        }

    def submit_task(self, prompt, duration=5, resolution="720p", ratio="16:9",
                    generate_audio=True, watermark=False, model="1.5-pro"):
        model_id = self.models.get(model, self.models["1.5-pro"])
        payload = {
            "model": model_id,
            "input": {"content": [{"type": "text", "text": prompt}]},
            "parameters": {
                "duration": duration,
                "resolution": resolution,
                "ratio": ratio,
                "generate_audio": generate_audio,
                "watermark": watermark,
                "execution_expires_after": 3600
            }
        }
        try:
            resp = requests.post(f"{self.base_url}/contents/generations/tasks", headers=self.headers, json=payload, timeout=30)
            resp.raise_for_status()
            return resp.json().get("output", {}).get("task_id")
        except requests.exceptions.RequestException as e:
            print(f"提交失败: {e}")
            if e.response is not None:
                print(f"状态码: {e.response.status_code}")
                print(f"响应内容: {e.response.text}")
            return None

    def query_task(self, task_id):
        try:
            resp = requests.get(f"{self.base_url}/contents/generations/tasks/{task_id}", headers=self.headers, timeout=30)
            resp.raise_for_status()
            data = resp.json().get("output", {})
            return {
                "status": data.get("task_status"),
                "video_urls": data.get("urls", []),
                "error": data.get("error_message")
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}

    def wait_for_completion(self, task_id, max_wait=600, interval=5):
        start = time.time()
        while time.time() - start < max_wait:
            result = self.query_task(task_id)
            status = result["status"]
            if status == "Success":
                return result
            elif status in ["Failure", "Expired"]:
                return result
            time.sleep(interval)
        return {"status": "Timeout", "error": "等待超时"}

    def download_video(self, url, save_dir="./generated_videos", filename=None):
        os.makedirs(save_dir, exist_ok=True)
        if not filename:
            filename = f"video_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
        elif not filename.endswith('.mp4'):
            filename += '.mp4'
        filepath = os.path.join(save_dir, filename)
        try:
            r = requests.get(url, timeout=60, stream=True)
            r.raise_for_status()
            with open(filepath, 'wb') as f:
                for chunk in r.iter_content(8192):
                    f.write(chunk)
            return filepath
        except Exception as e:
            print(f"下载失败: {e}")
            return None