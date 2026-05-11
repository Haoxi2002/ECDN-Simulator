import random

import pandas as pd

from util.entity import Request
from util.tool import URL_Generator, cal_cost


class Business:  # 业务
    def __init__(self, app_id: str, unit_price: float, cost_method: str, url_num: int, wave_file: str, group: str):
        self.app_id = app_id
        self.unit_price = unit_price
        self.cost_method = cost_method
        self.url_generator = URL_Generator(app_id, url_num)
        self.request_nums = pd.read_csv(f"./data/{wave_file}")['bandwidth']
        self.current_bandwidth = 0
        self.bandwidths = []
        self.costs = []
        self.url_num = url_num
        self.wave_file = wave_file
        self.group = group  # 添加组信息

    def send_request(self, request_handler, timestamp) -> bool:  # 输出是否(T/F)有没被处理的请求
        content_size = 8  # 每个请求大小8MB，要和node.py同步
        scale_size = 0.8  # 缩放比例，防止未处理的请求
        base_request_num = round(self.request_nums[timestamp / 300] * scale_size / content_size)
        request_num = base_request_num
        for j in range(request_num):
            request = Request(self.url_generator.get_url(timestamp), timestamp)
            response = request_handler.handle_request(request)
            if not response.handle_flag:
                return True
            self.current_bandwidth += response.content_size
        return False

    def record(self):
        self.bandwidths.append(self.current_bandwidth)
        self.current_bandwidth = 0

    def get_cost(self):
        return cal_cost(self.bandwidths, self.cost_method, self.unit_price)
