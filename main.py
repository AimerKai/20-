from machine import UART
import sensor, image, time, math
import os, tf

# 初始化串口 - UART2
uart = UART(2, baudrate=115200)  # 设置波特率 115200

# 初始化摄像头
sensor.reset()
sensor.set_pixformat(sensor.RGB565)
sensor.set_framesize(sensor.QVGA)
sensor.skip_frames(time=20)
sensor.set_auto_gain(False)
sensor.set_windowing((90, 33, 125, 111))  # 设置感兴趣区域
clock = time.clock()

# 加载模型和标签
object_net_path = "objectG.tflite"
object_labels = [line.rstrip() for line in open("/sd/objectG_labels.txt")]
object_net = tf.load(object_net_path, load_to_fb=True)

digit_net_path = "digit.tflite"
digit_labels = [line.strip() for line in open("/sd/digit_labels.txt")]
digit_net = tf.load(digit_net_path, load_to_fb=True)

# YOLO模型路径（用于检测数字区域）
yolo_model_path = 'yolo3_iou_smartcar_final_with_post_processing.tflite'
yolo_net = tf.load(yolo_model_path)

# 物体类别分组
electronics = ["鼠标", "键盘", "显示器", "头戴式耳机", "音响", "打印机", "手机"]
tools = ["扳手", "螺丝刀", "手电钻", "钳子", "万用表", "示波器", "电烙铁", "卷尺"]

# 稳定识别参数
STABLE_THRESHOLD = 3
prev_results = []
last_sent_result = ""

# 定义帧头帧尾（字节类型）
FRAME_HEADER = bytes([0xAA])
FRAME_TAIL = bytes([0xFF])

while True:
    img = sensor.snapshot()

    # 物体识别逻辑
    for rect in img.find_rects(threshold=30000):
        img.draw_rectangle(rect.rect(), color=(255, 0, 0))
        roi = img.copy(rect.rect())  # 获取矩形区域

        for obj in tf.classify(object_net, roi, min_scale=1.0, scale_mul=0.5, x_overlap=0.0, y_overlap=0.0):
            sorted_list = sorted(zip(object_labels, obj.output()), key=lambda x: x[1], reverse=True)
            label = sorted_list[0][0]
            confidence = sorted_list[0][1]

            if confidence > 0.5:  # 只发送置信度大于50%的结果
                print(f"物体识别: {label} (置信度: {confidence:.2f})")
                # 新增: 分类并发送a/b
                send_char = None
                if label in electronics:
                    send_char = b'a'
                elif label in tools:
                    send_char = b'b'
                if send_char is not None:
                    try:
                        packet = FRAME_HEADER + send_char + FRAME_TAIL
                        uart.write(packet)
                        print(f"发送分组: {send_char.decode()}")
                    except Exception as e:
                        print("发送失败:", e)

    # 数字识别逻辑
    detected_digits = []
    for obj in tf.detect(yolo_net, img):
        x1, y1, x2, y2, _, score = obj
        if score > 0.70:
            x = int(x1 * img.width())
            y = int(y1 * img.height())
            w = int((x2 - x1) * img.width())
            h = int((y2 - y1) * img.height())
            detected_digits.append((x, y, w, h))

    detected_digits.sort(key=lambda r: r[0])  # 按X坐标从左到右排序
    recognized_number = ""

    for (x, y, w, h) in detected_digits:
        try:
            roi = img.copy(1, 1, (x, y, w, h))
            for obj in tf.classify(digit_net, roi):
                output_probs = obj.output()
                sorted_list = sorted(zip(digit_labels, output_probs), key=lambda x: x[1], reverse=True)
                label = sorted_list[0][0]
                digit = label.split(':')[-1].strip()
                recognized_number += digit
                img.draw_rectangle((x, y, w, h), color=(0, 255, 0), thickness=2)
                img.draw_string(x, y - 20, digit, color=(255, 0, 0), scale=2)
        except Exception as e:
            print("数字分类失败:", e)

    if recognized_number != "":
        prev_results.append(recognized_number)
        if len(prev_results) > STABLE_THRESHOLD:
            prev_results.pop(0)

        if len(prev_results) == STABLE_THRESHOLD and all(r == recognized_number for r in prev_results):
            if recognized_number != last_sent_result:
                try:
                    print("数字识别（稳定）:", recognized_number)
                    # 新增：判断数字为单数或双数并发送 a/b
                    try:
                        num = int(recognized_number)
                        if 0 <= num <= 99:  # 确保数字在范围内
                            if num % 2 == 1:
                                send_char = b'a'  # 单数
                            else:
                                send_char = b'b'  # 双数
                            packet = FRAME_HEADER + send_char + FRAME_TAIL
                            uart.write(packet)
                            print(f"已发送奇偶分组: {send_char.decode()}")
                    except ValueError:
                        print("识别结果无法转换为整数:", recognized_number)
                    last_sent_result = recognized_number
                except Exception as e:
                    print("发送失败:", e)
    else:
        prev_results.clear()
