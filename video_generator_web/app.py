from flask import Flask, request, render_template, jsonify, send_file
from video_generator import DoubaoVideoGenerator
import os
import threading
import uuid
from dotenv import load_dotenv

load_dotenv()

print("API_KEY:", os.getenv("DOUBAO_API_KEY")[:5] + "...")  # 只显示前几位

app = Flask(__name__)

# 存储任务状态（简单内存存储，生产环境建议用Redis）
tasks = {}

# 初始化生成器
generator = DoubaoVideoGenerator()

@app.route('/')
def index():
    """显示表单页面"""
    return render_template('index.html')

@app.route('/submit', methods=['POST'])
def submit():
    """提交视频生成任务"""
    data = request.form
    prompt = data.get('prompt', '').strip()
    if not prompt:
        return jsonify({'error': '请输入视频描述'}), 400

    # 收集参数
    duration = int(data.get('duration', 5))
    resolution = data.get('resolution', '720p')
    ratio = data.get('ratio', '16:9')
    generate_audio = data.get('generate_audio') == 'on'

    # 提交任务到豆包API
    task_id = generator.submit_task(
        prompt=prompt,
        duration=duration,
        resolution=resolution,
        ratio=ratio,
        generate_audio=generate_audio,
        watermark=False
    )

    if not task_id:
        return jsonify({'error': '提交任务失败'}), 500

    # 记录任务信息
    tasks[task_id] = {
        'status': 'pending',
        'prompt': prompt,
        'params': data,
        'result': None
    }

    # 启动后台线程轮询任务结果
    def poll_task():
        result = generator.wait_for_completion(task_id, max_wait=600)
        if result['status'] == 'Success' and result.get('video_urls'):
            video_url = result['video_urls'][0]
            # 下载视频
            safe_prompt = "".join(c for c in prompt[:20] if c.isalnum() or c in " _-").strip()
            filename = f"{task_id}_{safe_prompt}.mp4"
            filepath = generator.download_video(video_url, save_dir='generated_videos', filename=filename)
            tasks[task_id]['status'] = 'completed'
            tasks[task_id]['result'] = {'filepath': filepath, 'filename': filename}
        else:
            tasks[task_id]['status'] = 'failed'
            tasks[task_id]['result'] = {'error': result.get('error', '未知错误')}

    thread = threading.Thread(target=poll_task)
    thread.daemon = True
    thread.start()

    return jsonify({'task_id': task_id, 'status': 'pending'})

@app.route('/status/<task_id>')
def status(task_id):
    """查询任务状态"""
    task = tasks.get(task_id)
    if not task:
        return jsonify({'error': '任务不存在'}), 404
    return jsonify({
        'status': task['status'],
        'result': task['result']
    })

@app.route('/download/<task_id>')
def download(task_id):
    """下载生成的视频"""
    task = tasks.get(task_id)
    if not task or task['status'] != 'completed':
        return jsonify({'error': '任务未完成或不存在'}), 404
    filepath = task['result']['filepath']
    if not os.path.exists(filepath):
        return jsonify({'error': '文件不存在'}), 404
    return send_file(filepath, as_attachment=True, download_name=task['result']['filename'])

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)