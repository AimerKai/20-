import sensor, image, time, math
from machine import UART
import pyb
from pyb import LED

class KalmanFilter:
    def __init__(self):
        self.x = 0
        self.P = 1
        self.Q = 0.01
        self.R = 0.1

    def update(self, measurement):
        x_pred = self.x
        P_pred = self.P + self.Q
        K = P_pred / (P_pred + self.R)
        self.x = x_pred + K * (measurement - x_pred)
        self.P = (1 - K) * P_pred
        return self.x

class DistanceFilter:
    def __init__(self, max_change_percent=30):
        self.last_distance = 0
        self.max_change_percent = max_change_percent
        self.initialized = False

    def update(self, current_distance):
        if not self.initialized:
            self.last_distance = current_distance
            self.initialized = True
            return current_distance

        # 计算允许的最大变化量
        max_change = self.last_distance * (self.max_change_percent / 100)

        # 如果变化超过阈值，则使用上一次的值
        if abs(current_distance - self.last_distance) > max_change:
            return self.last_distance

        # 否则更新并返回当前值
        self.last_distance = current_distance
        return current_distance

def init_hardware():
    white_led = LED(4)
    white_led.on()

    sensor.reset()
    sensor.set_pixformat(sensor.RGB565)
    sensor.set_framesize(sensor.QVGA)
    sensor.skip_frames(time = 2000)
    sensor.set_auto_gain(False)
    sensor.set_auto_whitebal(False)

    uart = UART(2, 115200, timeout_char=1000)

    return white_led, uart

def detect_red_square(img, red_threshold):
    blobs = img.find_blobs([red_threshold], pixels_threshold=100, area_threshold=100)

    if not blobs:
        return False, 0, 0, 0, 0, 0

    best_rect = None
    max_rectangularity = 0
    img_center_x = img.width() / 2
    img_center_y = img.height() / 2

    for blob in blobs:
        rect_area = blob.rect()[2] * blob.rect()[3]
        rectangularity = blob.pixels() / rect_area if rect_area > 0 else 0
        aspect_ratio = max(blob.w(), blob.h()) / min(blob.w(), blob.h()) if min(blob.w(), blob.h()) > 0 else 0

        if rectangularity > max_rectangularity and 0.8 < aspect_ratio < 1.2:
            max_rectangularity = rectangularity
            best_rect = blob

    if best_rect is None:
        return False, 0, 0, 0, 0, 0

    x, y, w, h = best_rect.rect()
    img.draw_rectangle(x, y, w, h)
    img.draw_cross(best_rect.cx(), best_rect.cy())
    img.draw_cross(int(img_center_x), int(img_center_y))

    # 相对坐标
    relative_x = best_rect.cx() - img_center_x
    relative_y = img_center_y - best_rect.cy()

    # 计算实际物理距离 (单位: 厘米)
    # 假设红色方块实际宽度为10厘米，相机焦距为2.33毫米
    actual_distance = (1200 * 2330) / (best_rect.w() * 0.1) if best_rect.w() > 0 else 0

    return True, best_rect.cx(), best_rect.cy(), relative_x, relative_y, actual_distance

def format_data(x, y, rel_x, rel_y, actual_dist):
    """格式化数据: A+x坐标+y坐标+相对X+相对Y+实际距离+B"""
    x = max(0, min(x, 999))
    y = max(0, min(y, 999))
    rel_x = max(-99, min(rel_x, 99))
    rel_y = max(-99, min(rel_y, 99))
    actual_dist = min(actual_dist, 9999)  # 实际距离扩展为4位

    x_str = f"{x:03d}"
    y_str = f"{y:03d}"
    rel_x_str = f"{int(rel_x):+03d}"
    rel_y_str = f"{int(rel_y):+03d}"
    actual_dist_str = f"{int(actual_dist):04d}"

    return f"A{x_str}{y_str}{rel_x_str}{rel_y_str}{actual_dist_str}B"

def main():
    led, uart = init_hardware()
    red_threshold = (41, 100, 27, 127, 18, 127)
    kf_x = KalmanFilter()
    kf_y = KalmanFilter()
    dist_filter = DistanceFilter(max_change_percent=30)  # 创建距离过滤器，允许30%的变化

    send_counter = 0

    try:
        while True:
            img = sensor.snapshot()

            detected, x, y, rel_x, rel_y, actual_dist = detect_red_square(img, red_threshold)

            if detected:
                filtered_x = kf_x.update(x)
                filtered_y = kf_y.update(y)
                filtered_dist = dist_filter.update(actual_dist)  # 应用距离过滤

                # 打印滤波后的距离
                print(f"检测到红色方块 - X: {int(filtered_x)}, Y: {int(filtered_y)}, 实际距离: {int(filtered_dist)}cm, 相对位置: ({int(rel_x)}, {int(rel_y)})")
            else:
                print("未检测到红色方块")
                filtered_x, filtered_y, filtered_dist = 0, 0, 0

            send_data = format_data(int(filtered_x), int(filtered_y), rel_x, rel_y, filtered_dist)

            try:
                bytes_sent = uart.write(send_data)
                if bytes_sent is not None:
                    send_counter += 1
                    print(f"已发送: {send_data}")
                else:
                    print("警告: 串口发送失败")
            except Exception as e:
                print(f"错误: 串口发送异常 - {str(e)}")

            time.sleep_ms(10)  # OpenMV IDE使用sleep_ms()而非sleep()

    except KeyboardInterrupt:
        print("程序已停止")
        led.off()

if __name__ == "__main__":
    main()
