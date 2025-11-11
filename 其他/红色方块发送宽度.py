import sensor, image, time
from machine import UART
import pyb
from pyb import LED

white = LED(4)   # 定义一个LED4  照明灯
white.on()

sensor.reset()
sensor.set_pixformat(sensor.RGB565)  # 使用最基本的RGB格式
sensor.set_framesize(sensor.QVGA)
sensor.skip_frames(time = 2000)
sensor.set_auto_gain(False)
sensor.set_auto_whitebal(False)

# 初始化串口，添加超时设置
uart = UART(2, 115200, timeout_char=1000)  # 添加超时设置，便于调试

red_threshold = (9, 100, 18, 34, 15, 127)

# 初始化计数器，用于统计发送次数
send_counter = 0

while(True):
    img = sensor.snapshot()

    # 查找红色色块
    blobs = img.find_blobs([red_threshold], pixels_threshold=100, area_threshold=100)

    detected = False
    blob_width = 0
    x_coord = 0
    y_coord = 0

    if blobs:
        # 获取最大的色块
        max_blob = max(blobs, key=lambda b: b.pixels())

        # 绘制矩形框
        x, y, w, h = max_blob.rect()
        img.draw_rectangle(x, y, w, h)

        # 绘制中心点
        img.draw_cross(max_blob.cx(), max_blob.cy())

        # 获取最大色块的宽度和位置
        blob_width = max_blob.w()
        x_coord = max_blob.cx()
        y_coord = max_blob.cy()

        # 标记为已检测到物体
        detected = True

        # 打印位置和宽度信息
        print(f"检测到物体 - X: {x_coord}, Y: {y_coord}, 宽度: {blob_width}")
    else:
        # 没有检测到红色色块时
        print("未检测到红色物体")

    # 格式化数据为要求的格式: 帧头(5位)+宽度+x坐标+y坐标+帧尾
    # 确保x和y坐标为三位数，不足三位前面补0
    x_str = f"{x_coord:03d}"
    y_str = f"{y_coord:03d}"

    # 确保宽度为3位数，不足三位前面补0
    width_str = f"{blob_width:03d}"

    # 构建完整的发送字符串
    send_data = f"A{width_str}{x_str}{y_str}B"

    # 增加调试输出
    print(f"准备发送数据: {send_data}")

    # 尝试发送数据并获取发送的字节数
    try:
        bytes_sent = uart.write(send_data)
        if bytes_sent is not None:
            send_counter += 1
            print(f"已通过串口发送 {bytes_sent} 字节: {send_data}")
            #print(f"总发送次数: {send_counter}")
        else:
            print("警告: 串口发送返回None，可能发送失败")
    except Exception as e:
        print(f"错误: 串口发送异常 - {str(e)}")

    # 短暂延时，避免发送过于频繁
    time.sleep(0.01)
