import pandas as pd
import json
import tqdm
import sys
import concurrent.futures
import copy
from multiprocessing import cpu_count
import numpy as np

from node import Node
from hash_ring import HashRing
from request_handler import RequestHandler
from business import Business
from util.tool import Hostname_Generator


def process_timestamp_batch(batch_data):
    """处理一批时间步的函数"""
    timestamp_batch, businesses_data, request_handlers_data, nodes_data = batch_data
    
    # 重新创建对象实例（避免pickle问题）
    businesses = []
    for biz_data in businesses_data:
        business = Business(
            app_id=biz_data['app_id'],
            unit_price=biz_data['unit_price'],
            cost_method=biz_data['cost_method'],
            url_num=biz_data['url_num'],
            wave_file=biz_data['wave_file'],
            group=biz_data['group']
        )
        businesses.append(business)
    
    # 重新创建节点
    hostname_generator = Hostname_Generator()
    nodes = {}
    for group, group_nodes_data in nodes_data.items():
        nodes[group] = []
        for node_data in group_nodes_data:
            node = Node(
                uuid=node_data['uuid'],
                hostname=hostname_generator.generate(),
                cache=node_data['cache'],
                bandwidth=node_data['bandwidth'],
                unit_price=node_data['unit_price'],
                cost_method=node_data['cost_method']
            )
            nodes[group].append(node)
    
    # 重新创建哈希环和请求处理器
    hash_rings = {group: HashRing(group_nodes) for group, group_nodes in nodes.items()}
    request_handlers = {group: RequestHandler(hash_ring) for group, hash_ring in hash_rings.items()}
    
    # 处理时间步批次
    batch_results = {
        'node_bandwidths': {},  # {node_uuid: [bandwidth_list]}
        'business_bandwidths': {},  # {business_app_id: [bandwidth_list]}
        'daily_costs': [],  # 每日成本计算结果
        'timestamps': timestamp_batch
    }
    
    # 初始化带宽记录字典
    for group_nodes in nodes.values():
        for node in group_nodes:
            batch_results['node_bandwidths'][node.uuid] = []
    
    for business in businesses:
        batch_results['business_bandwidths'][business.app_id] = []
    
    # 处理每个时间步
    for timestamp in timestamp_batch:
        # 业务发送请求
        for business in businesses:
            if business.send_request(request_handlers[business.group], timestamp):
                raise RuntimeError("There are unprocessed requests present!")
        
        # 记录节点状态
        daily_cost_adjustment = 0
        for group_nodes in nodes.values():
            for node in group_nodes:
                batch_results['node_bandwidths'][node.uuid].append(node.current_bandwidth)
                node.record()
                # 处理每日成本计算
                if node.cost_method in ['type95', 'night95'] and timestamp % 86400 == 86100:
                    daily_cost_adjustment -= node.get_cost()
        
        # 记录业务状态
        for business in businesses:
            batch_results['business_bandwidths'][business.app_id].append(business.current_bandwidth)
            business.record()
            # 处理每日成本计算
            if business.cost_method == 'type95' and timestamp % 86400 == 86100:
                daily_cost_adjustment += business.get_cost()
        
        # 记录每日成本调整
        if daily_cost_adjustment != 0:
            batch_results['daily_costs'].append({
                'timestamp': timestamp,
                'cost_adjustment': daily_cost_adjustment
            })
    
    return batch_results


def aggregate_results(all_batch_results, original_nodes, original_businesses):
    """聚合所有批次的结果"""
    # 重建完整的带宽时间序列
    for group_nodes in original_nodes.values():
        for node in group_nodes:
            node.bandwidths = []
            
    for business in original_businesses:
        business.bandwidths = []
    
    # 按时间戳排序所有批次
    all_batch_results.sort(key=lambda x: x['timestamps'][0] if x['timestamps'] else 0)
    
    # 聚合带宽数据
    for batch_result in all_batch_results:
        # 聚合节点带宽
        for group_nodes in original_nodes.values():
            for node in group_nodes:
                if node.uuid in batch_result['node_bandwidths']:
                    node.bandwidths.extend(batch_result['node_bandwidths'][node.uuid])
        
        # 聚合业务带宽
        for business in original_businesses:
            if business.app_id in batch_result['business_bandwidths']:
                business.bandwidths.extend(batch_result['business_bandwidths'][business.app_id])
    
    # 计算每日成本调整总和
    total_daily_cost = 0
    for batch_result in all_batch_results:
        for daily_cost in batch_result['daily_costs']:
            total_daily_cost += daily_cost['cost_adjustment']
    
    return total_daily_cost


def main(settings_file: str = 'settings.json'):
    setting = json.load(open(settings_file, 'r', encoding='utf-8'))

    # 初始化节点
    nodes = {}
    hostname_generator = Hostname_Generator()
    
    # 为每个组创建独立的节点列表
    for group, group_nodes in setting['nodes'].items():
        nodes[group] = []
        for node_config in group_nodes:
            nodes[group].append(Node(
                uuid=node_config['device_uuid'],
                hostname=hostname_generator.generate(),
                cache=node_config['cache'],
                bandwidth=node_config['bandwidth'],
                unit_price=node_config['unit_price'],
                cost_method=node_config['cost_method']
            ))

    # 初始化业务
    businesses = []
    for business in setting['businesses']:
        # 找到业务所属的组
        business_group = None
        for group, group_businesses in setting['business_groups'].items():
            if business['app_id'] in group_businesses:
                business_group = group
                break
        
        if business_group is None:
            print(f"Warning: Business {business['app_id']} not assigned to any group")
            continue
            
        businesses.append(Business(
            app_id=business['app_id'],
            unit_price=business['unit_price'],
            cost_method=business['cost_method'],
            url_num=business['url_num'],
            wave_file=business['wave_file'],
            group=business_group
        ))

    # 准备并发处理
    total_timestamps = list(range(0, 2678400, 300))
    
    # 根据CPU核心数决定进程数（留一些余量给系统）
    n_processes = min(60, cpu_count() - 4)  # 最多60个进程，至少留4个核心
    batch_size = max(1, len(total_timestamps) // n_processes)
    
    print(f"使用 {n_processes} 个进程处理 {len(total_timestamps)} 个时间步")
    print(f"每批处理 {batch_size} 个时间步")
    
    # 分批时间步
    timestamp_batches = [
        total_timestamps[i:i + batch_size] 
        for i in range(0, len(total_timestamps), batch_size)
    ]
    
    # 准备数据（序列化友好的格式）
    businesses_data = []
    for business in businesses:
        businesses_data.append({
            'app_id': business.app_id,
            'unit_price': business.unit_price,
            'cost_method': business.cost_method,
            'url_num': business.url_num,
            'wave_file': business.wave_file,
            'group': business.group
        })
    
    nodes_data = {}
    for group, group_nodes in nodes.items():
        nodes_data[group] = []
        for node in group_nodes:
            nodes_data[group].append({
                'uuid': node.uuid,
                'cache': node.cache_size,
                'bandwidth': node.bandwidth,
                'unit_price': node.unit_price,
                'cost_method': node.cost_method
            })
    
    # 准备批次数据
    batch_data_list = []
    for batch in timestamp_batches:
        batch_data_list.append((batch, businesses_data, {}, nodes_data))
    
    # 并发执行
    print("开始并发处理...")
    all_batch_results = []
    
    with concurrent.futures.ProcessPoolExecutor(max_workers=n_processes) as executor:
        # 提交所有任务
        future_to_batch = {
            executor.submit(process_timestamp_batch, batch_data): i 
            for i, batch_data in enumerate(batch_data_list)
        }
        
        # 收集结果（带进度条）
        with tqdm.tqdm(total=len(future_to_batch), desc="Processing batches") as pbar:
            for future in concurrent.futures.as_completed(future_to_batch):
                batch_idx = future_to_batch[future]
                try:
                    result = future.result()
                    all_batch_results.append(result)
                    pbar.update(1)
                except Exception as exc:
                    print(f'批次 {batch_idx} 产生异常: {exc}')
                    print("立即终止所有进程...")
                    # 取消所有未完成的任务
                    for remaining_future in future_to_batch:
                        remaining_future.cancel()
                    # 强制关闭执行器
                    executor.shutdown(wait=False)
                    # 返回错误信号
                    sys.exit(1)

    print("聚合结果...")
    # 聚合结果（对日95和晚高峰95）
    tot_cost = aggregate_results(all_batch_results, nodes, businesses) / 31

    # 计算最终成本
    print("计算最终成本...")
    result_bandwidth = pd.DataFrame(columns=['uuid', 'up_bandwidth', 'unit_price', 'cost_method'] + [i for i in range(12 * 24 * 31)])
    
    for group_nodes in nodes.values():
        for node in group_nodes:
            if node.cost_method == 'monthly95':
                tot_cost -= node.get_cost()
            if node.cost_method == 'fixed':
                tot_cost -= node.get_cost()
    #         new_row = pd.DataFrame([[node.uuid, node.bandwidth, node.unit_price, node.cost_method] + node.bandwidths],
    #                              columns=['uuid', 'up_bandwidth', 'unit_price', 'cost_method'] + [i for i in range(12 * 24 * 31)])
    #         result_bandwidth = pd.concat([result_bandwidth, new_row], ignore_index=True)
    #
    # result_bandwidth = result_bandwidth.sort_values('uuid')
    # result_bandwidth.to_csv('results/bandwidth.csv', index=False)

    for business in businesses:
        if business.cost_method == 'monthly95':
            tot_cost += business.get_cost()
    
    print('Total Profit: ' + str(tot_cost))
    return tot_cost


if __name__ == "__main__":
    # 支持命令行参数传递settings文件路径
    if len(sys.argv) > 1:
        settings_file = sys.argv[1]
    else:
        settings_file = 'settings.json'
    
    main(settings_file)
