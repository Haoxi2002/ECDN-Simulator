from math import ceil

from util.entity import Response, Request
from util.tool import cdn_hash, cal_cost
from collections import OrderedDict


class Node:
    def __init__(self, uuid: str, hostname: str, cache: float, bandwidth: float, unit_price: float, cost_method: str):
        self.uuid = uuid
        self.hostname = hostname
        self.cache_size = cache
        self.bandwidth = bandwidth
        self.unit_price = unit_price
        self.cost_method = cost_method
        self.virtual_nodes = self.generate_virtual_nodes()
        self.cache = OrderedDict()  # 使用有序字典模拟缓存，键为资源路径，值为资源大小和时间戳
        self.current_bandwidth = 0
        self.bandwidths = []
        self.costs = []

    def generate_virtual_nodes(self):
        virtual_nodes = {}
        num_virtual_nodes = ceil(self.bandwidth / 10)  # 每 10MB 对应一个虚拟节点
        if self.cost_method == 'fixed':
            num_virtual_nodes *= 10
        for i in range(num_virtual_nodes):
            virtual_node_key = f"{self.hostname}{i}" if i != 0 else self.hostname
            virtual_node_hash = cdn_hash(virtual_node_key)
            virtual_nodes[virtual_node_hash] = self
        return virtual_nodes

    def handle_request_node(self, request: Request):
        """处理请求，先查缓存，缓存未命中则回源"""
        content_size = 8
        if self.current_bandwidth + content_size >= self.bandwidth:  # 带宽超限，可设置为最大带宽的百分比
            return Response(handle_flag=False)
        if self.cost_method == "night95" and (request.timestamp % 86400 < 72000 or request.timestamp % 86400 >= 82800):  # 晚高峰节点不承担非晚高峰请求
            return Response(handle_flag=False)
        response = Response(fetch_flag=False, content_size=content_size, handle_flag=True)
        self.current_bandwidth += response.content_size
        return response

    def record(self):
        self.bandwidths.append(self.current_bandwidth)
        self.current_bandwidth = 0

    def get_cost(self):
        return cal_cost(self.bandwidths, self.cost_method, self.unit_price, self.bandwidth)
