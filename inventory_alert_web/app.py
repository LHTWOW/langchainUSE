from flask import Flask, render_template, request, redirect, url_for, send_file, flash
import pandas as pd
import os
from datetime import datetime
import uuid

# 初始化Flask应用
app = Flask(__name__)
app.config['SECRET_KEY'] = 'inventory_alert_2026'  # 用于flash提示
app.config['UPLOAD_FOLDER'] = 'uploads'  # 上传文件目录
app.config['REPORT_FOLDER'] = 'reports'  # 报告存储目录
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 最大上传16MB

# 创建必要目录
for folder in [app.config['UPLOAD_FOLDER'], app.config['REPORT_FOLDER']]:
    if not os.path.exists(folder):
        os.makedirs(folder)


# 库存预警核心类（复用之前的逻辑，适配网页）
class RetailInventoryAlert:
    def __init__(self, inventory_file_path, alert_threshold=10, emergency_threshold=5):
        self.inventory_file = inventory_file_path
        self.alert_threshold = alert_threshold
        self.emergency_threshold = emergency_threshold
        self.inventory_data = None
        self.alert_result = None
        self.report_id = str(uuid.uuid4())[:8]  # 生成唯一报告ID

    def load_inventory_data(self):
        """加载并校验库存数据"""
        try:
            # 支持CSV和Excel格式
            if self.inventory_file.endswith('.csv'):
                self.inventory_data = pd.read_csv(self.inventory_file, encoding='utf-8')
            elif self.inventory_file.endswith(('.xlsx', '.xls')):
                self.inventory_data = pd.read_excel(self.inventory_file)
            else:
                raise ValueError("仅支持CSV/Excel格式文件")

            # 校验必要列
            required_columns = ['商品编码', '商品名称', '门店名称', '当前库存', '销售单价']
            missing_cols = [col for col in required_columns if col not in self.inventory_data.columns]
            if missing_cols:
                raise ValueError(f"缺少必要列：{missing_cols}")

            # 数据类型转换
            self.inventory_data['当前库存'] = pd.to_numeric(self.inventory_data['当前库存'], errors='coerce')
            return True
        except Exception as e:
            raise Exception(f"数据加载失败：{str(e)}")

    def generate_alert(self):
        """生成预警结果"""
        if self.inventory_data is None:
            raise Exception("请先加载库存数据")

        alert_df = self.inventory_data.copy()

        # 判断预警等级
        def get_alert_level(inventory):
            if pd.isna(inventory):
                return "数据异常"
            elif inventory < self.emergency_threshold:
                return "紧急预警"
            elif inventory < self.alert_threshold:
                return "普通预警"
            else:
                return "库存正常"

        alert_df['预警等级'] = alert_df['当前库存'].apply(get_alert_level)

        # 生成补货建议
        def get_restock_suggestion(row):
            if row['预警等级'] == "紧急预警":
                suggest_qty = max(20 - row['当前库存'], 10)
                return f"建议补货{suggest_qty}件，优先配送至{row['门店名称']}"
            else:
                return "-"

        alert_df['补货建议'] = alert_df.apply(get_restock_suggestion, axis=1)
        self.alert_result = alert_df
        return alert_df

    def export_reports(self):
        """导出CSV和TXT报告"""
        if self.alert_result is None:
            raise Exception("请先生成预警结果")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        # CSV报告路径
        csv_filename = f"库存预警报告_{self.report_id}_{timestamp}.csv"
        csv_path = os.path.join(app.config['REPORT_FOLDER'], csv_filename)
        self.alert_result.to_csv(csv_path, index=False, encoding='utf-8-sig')

        # TXT报告路径
        txt_filename = f"库存预警报告_{self.report_id}_{timestamp}.txt"
        txt_path = os.path.join(app.config['REPORT_FOLDER'], txt_filename)
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write(f"          零售门店库存预警报告 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
            alert_goods = self.alert_result[self.alert_result['预警等级'].isin(['紧急预警', '普通预警'])]
            if len(alert_goods) == 0:
                f.write("🎉 暂无库存预警商品，所有商品库存正常！\n")
            else:
                f.write(f"⚠️  共检测到{len(alert_goods)}件预警商品：\n\n")
                for idx, row in alert_goods.iterrows():
                    f.write(f"【{row['预警等级']}】\n")
                    f.write(f"  门店：{row['门店名称']} | 商品：{row['商品名称']}（编码：{row['商品编码']}）\n")
                    f.write(f"  当前库存：{row['当前库存']}件 | 销售单价：¥{row['销售单价']}\n")
                    f.write(f"  补货建议：{row['补货建议']}\n")
                    f.write("-" * 50 + "\n")

        # 统计信息
        stats = {
            "total": len(self.alert_result),
            "emergency": len(self.alert_result[self.alert_result['预警等级'] == '紧急预警']),
            "normal_alert": len(self.alert_result[self.alert_result['预警等级'] == '普通预警']),
            "normal": len(self.alert_result[self.alert_result['预警等级'] == '库存正常']),
            "abnormal": len(self.alert_result[self.alert_result['预警等级'] == '数据异常']),
            "csv_path": csv_path,
            "txt_path": txt_path,
            "report_id": self.report_id
        }
        return stats


# 首页路由
@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        # 1. 检查文件是否上传
        if 'inventory_file' not in request.files:
            flash('请选择要上传的库存数据文件！', 'error')
            return redirect(request.url)

        file = request.files['inventory_file']
        if file.filename == '':
            flash('请选择文件！', 'error')
            return redirect(request.url)

        # 2. 校验文件格式
        allowed_extensions = {'csv', 'xlsx', 'xls'}
        if '.' not in file.filename or file.filename.rsplit('.', 1)[1].lower() not in allowed_extensions:
            flash('仅支持CSV、Excel格式文件！', 'error')
            return redirect(request.url)

        # 3. 保存上传文件
        filename = f"{uuid.uuid4()}_{file.filename}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)

        # 4. 获取预警参数
        try:
            alert_threshold = int(request.form.get('alert_threshold', 10))
            emergency_threshold = int(request.form.get('emergency_threshold', 5))
            if emergency_threshold >= alert_threshold:
                flash('紧急预警阈值必须小于普通预警阈值！', 'error')
                os.remove(file_path)  # 删除错误文件
                return redirect(request.url)
        except ValueError:
            flash('预警阈值必须是数字！', 'error')
            os.remove(file_path)
            return redirect(request.url)

        # 5. 执行库存预警分析
        try:
            alert_helper = RetailInventoryAlert(
                inventory_file_path=file_path,
                alert_threshold=alert_threshold,
                emergency_threshold=emergency_threshold
            )
            alert_helper.load_inventory_data()
            alert_helper.generate_alert()
            stats = alert_helper.export_reports()

            # 传递数据到报告页
            # 生成报告时间（格式化字符串）
            report_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            return render_template('report.html',
                                   stats=stats,
                                   alert_data=alert_helper.alert_result.to_dict('records'),
                                   report_time=report_time)  # 新增：传递生成时间
        except Exception as e:
            flash(f"分析失败：{str(e)}", 'error')
            os.remove(file_path)
            return redirect(request.url)

    # GET请求返回首页
    return render_template('index.html')


# 下载报告路由
@app.route('/download/<path:filename>')
def download_file(filename):
    file_path = os.path.join(app.config['REPORT_FOLDER'], filename)
    if os.path.exists(file_path):
        return send_file(file_path, as_attachment=True)
    else:
        flash('报告文件不存在！', 'error')
        return redirect(url_for('index'))


# 主函数
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)