import sensor, image, time
from machine import UART
import pyb
from pyb import LED

class ValueFilter:
    def __init__(self, max_change=50, initial_value=0):
        """
        数值过滤器，用于平滑处理测量值，避免突变

        参数:
            max_change: 允许的最大变化量（绝对值）
            initial_value: 初始值
        """
        self.max_change = max_change
        self.last_value = initial_value
        self.initialized = False if initial_value == 0 else True

    def update(self, current_value):
        """
        更新并过滤数值

        参数:
            current_value: 当前测量值

        返回:
            过滤后的数值
        """
        # 如果还未初始化，直接使用当前值作为初始值
        if not self.initialized:
            self.last_value = current_value
            self.initialized = True
            return current_value

        # 如果变化超过阈值，则使用上一次的值
        if abs(current_value - self.last_value) > self.max_change:
            print(f"数值突变警告: 上一次 {self.last_value} -> 当前 {current_value}, 变化超过 {self.max_change}")
            return self.last_value

        # 否则更新并返回当前值
        self.last_value = current_value
        return current_value

white = LED(4)   # 定义LED4作为照明灯
white.on()

sensor.reset()
sensor.set_pixformat(sensor.RGB565)
sensor.set_framesize(sensor.QVGA)
sensor.skip_frames(time=2000)
sensor.set_auto_gain(False)
sensor.set_auto_whitebal(False)

# 初始化串口，添加超时设置
uart = UART(2, 115200, timeout_char=1000)

red_threshold = (9, 100, 18, 34, 15, 127)

# 初始化宽度过滤器，允许最大50的变化量
width_filter = ValueFilter(max_change=50)

# 初始化计数器
send_counter = 0

while True:
    img = sensor.snapshot()

    blobs = img.find_blobs([red_threshold], pixels_threshold=100, area_threshold=100)

    detected = False
    blob_width = 0
    x_coord = 0
    y_coord = 0

    if blobs:
        # 获取最大的色块
        max_blob = max(blobs, key=lambda b: b.pixels())

        # 绘制矩形框和中心点
        x, y, w, h = max_blob.rect()
        img.draw_rectangle(x, y, w, h)
        img.draw_cross(max_blob.cx(), max_blob.cy())

        # 获取色块参数
        blob_width = max_blob.w()
        x_coord = max_blob.cx()
        y_coord = max_blob.cy()
        detected = True

        # 应用宽度过滤
        filtered_width = width_filter.update(blob_width)

        print(f"检测到物体 - X: {x_coord}, Y: {y_coord}, 原始宽度: {blob_width}, 过滤后宽度: {filtered_width}")
    else:
        print("未检测到红色物体")
        filtered_width = 0

    # 格式化数据: A+宽度(3位)+X(3位)+Y(3位)+B
    width_str = f"{int(filtered_width):03d}"
    x_str = f"{x_coord:03d}"
    y_str = f"{y_coord:03d}"
    send_data = f"A{width_str}{x_str}{y_str}B"

    print(f"准备发送数据: {send_data}")

    # 发送数据并处理异常
    try:
        bytes_sent = uart.write(send_data)
        if bytes_sent is not None:
            send_counter += 1
            print(f"已发送 {bytes_sent} 字节: {send_data}")
        else:
            print("警告: 串口发送失败")
    except Exception as e:
        print(f"串口发送错误: {str(e)}")

    time.sleep(0.01)
