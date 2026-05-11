import json
import copy
import time
import subprocess
import pandas as pd
import numpy as np
from datetime import datetime
import random
from typing import Dict, List, Tuple, Any

class CDNOptimizer:
    def __init__(self):
        self.results = []
        self.start_time = time.time()
        self.max_runtime = 3600  # 60分钟
        self.baseline_profit = None
        
    def log(self, message: str):
        elapsed = (time.time() - self.start_time) / 60
        print(f"[{elapsed:.1f}分钟] {message}")
        
    def load_current_config(self) -> Dict:
        """加载当前配置"""
        with open('settings.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def load_resource_pool(self) -> List[Dict]:
        """加载资源池"""
        pool_file = f'data/json/pool_isp1.json'
        with open(pool_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def analyze_business_requirements(self) -> Dict:
        """分析业务需求"""
        config = self.load_current_config()
        requirements = {}
        
        for business in config['businesses']:
            app_id = business['app_id']
            wave_file = business['wave_file']
            
            # 读取带宽需求数据
            try:
                wave_data = pd.read_csv(f"data/{wave_file}")
                max_bandwidth = wave_data['bandwidth'].max()
                avg_bandwidth = wave_data['bandwidth'].mean()
                requirements[app_id] = {
                    'max_bandwidth': max_bandwidth,
                    'avg_bandwidth': avg_bandwidth,
                    'unit_price': business['unit_price']
                }
            except:
                # 如果文件不存在，使用默认值
                requirements[app_id] = {
                    'max_bandwidth': 10000,
                    'avg_bandwidth': 5000,
                    'unit_price': business['unit_price']
                }
        
        # 计算业务组需求
        group_requirements = {}
        for group, businesses in config['business_groups'].items():
            total_max = sum(requirements.get(biz, {}).get('max_bandwidth', 0) for biz in businesses)
            total_avg = sum(requirements.get(biz, {}).get('avg_bandwidth', 0) for biz in businesses)
            avg_unit_price = np.mean([requirements.get(biz, {}).get('unit_price', 0) for biz in businesses])
            
            group_requirements[group] = {
                'max_bandwidth': total_max,
                'avg_bandwidth': total_avg,
                'avg_unit_price': avg_unit_price,
                'businesses': businesses
            }
        
        return group_requirements
    
    def run_main_and_get_profit(self, max_retries: int = 5) -> Tuple[float, bool]:
        """执行main.py并获取利润"""
        for attempt in range(max_retries):
            try:
                result = subprocess.run(['python', 'main.py'], 
                                      capture_output=True, text=True, timeout=600)
                
                if result.returncode == 0:
                    # 解析输出获取利润
                    output = result.stdout
                    if "Total Profit:" in output:
                        profit_line = [line for line in output.split('\n') if 'Total Profit:' in line][-1]
                        profit = float(profit_line.split('Total Profit:')[1].strip())
                        return profit, True
                    else:
                        self.log(f"未找到利润信息，尝试 {attempt + 1}/{max_retries}")
                        continue
                else:
                    error_msg = result.stderr
                    if "unprocessed requests" in error_msg:
                        self.log(f"检测到未处理请求，尝试 {attempt + 1}/{max_retries}")
                        # 如果是未处理请求，可以尝试调整配置
                        if attempt < max_retries - 1:
                            self._adjust_for_unprocessed_requests()
                        continue
                    else:
                        self.log(f"执行错误: {error_msg}")
                        return 0, False
                        
            except subprocess.TimeoutExpired:
                self.log(f"执行超时，尝试 {attempt + 1}/{max_retries}")
                continue
                
        return 0, False
    
    def _adjust_for_unprocessed_requests(self):
        """调整配置以处理未处理的请求"""
        config = self.load_current_config()
        pool = self.load_resource_pool()
        
        # 简单策略：为每个组添加更多节点
        used_uuids = set()
        for group_nodes in config['nodes'].values():
            for node in group_nodes:
                used_uuids.add(node['device_uuid'])
        
        available_nodes = [node for node in pool if node['device_uuid'] not in used_uuids]
        available_nodes.sort(key=lambda x: x['unit_price'])  # 按成本排序
        
        # 为每个组添加一些低成本节点
        for group in config['nodes'].keys():
            if available_nodes:
                additional_node = available_nodes.pop(0)
                config['nodes'][group].append(additional_node)
        
        self.save_config(config)
    
    def save_config(self, config: Dict):
        """保存配置到settings.json"""
        with open('settings.json', 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    
    def backup_config(self, suffix: str = ""):
        """备份当前配置"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"settings_backup_{timestamp}_{suffix}.json"
        
        config = self.load_current_config()
        with open(backup_name, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        return backup_name
    
    def algorithm_1_cost_efficiency(self) -> Dict:
        """算法1：成本效率优先分配"""
        self.log("执行算法1：成本效率优先分配")
        
        config = self.load_current_config()
        pool = self.load_resource_pool()
        group_reqs = self.analyze_business_requirements()
        
        # 计算成本效率比（unit_price / bandwidth）
        for node in pool:
            node['cost_efficiency'] = node['unit_price'] / max(node['bandwidth'], 1)
        
        # 按成本效率排序（低成本高带宽优先）
        pool.sort(key=lambda x: x['cost_efficiency'])
        
        # 按业务组收益排序
        groups = list(group_reqs.keys())
        groups.sort(key=lambda g: group_reqs[g]['avg_unit_price'], reverse=True)
        
        # 重新分配
        new_allocation = {group: [] for group in groups}
        
        # 确保每个组至少有基本带宽
        for group in groups:
            required_bandwidth = group_reqs[group]['max_bandwidth'] * 1.2  # 20%余量
            allocated_bandwidth = 0
            
            while allocated_bandwidth < required_bandwidth and pool:
                node = pool.pop(0)
                new_allocation[group].append(node)
                allocated_bandwidth += node['bandwidth']
        
        # 分配剩余节点给高收益组
        for node in pool:
            best_group = groups[0]  # 最高收益组
            new_allocation[best_group].append(node)
        
        # 更新配置
        config['nodes'] = new_allocation
        return config
    
    def algorithm_2_load_balance(self) -> Dict:
        """算法2：负载均衡优化"""
        self.log("执行算法2：负载均衡优化")
        
        config = self.load_current_config()
        pool = self.load_resource_pool()
        group_reqs = self.analyze_business_requirements()
        
        # 计算各组需求比例
        total_demand = sum(req['max_bandwidth'] for req in group_reqs.values())
        total_supply = sum(node['bandwidth'] for node in pool)
        
        new_allocation = {group: [] for group in group_reqs.keys()}
        
        # 按需求比例分配
        for group, req in group_reqs.items():
            target_ratio = req['max_bandwidth'] / total_demand
            target_bandwidth = total_supply * target_ratio * 1.1  # 10%余量
            
            allocated_bandwidth = 0
            available_nodes = [n for n in pool if n not in sum(new_allocation.values(), [])]
            
            # 优先选择适合的节点类型
            if group in ['app2', 'app1']:  # 高流量业务
                # 优先选择fixed和monthly95节点
                suitable_nodes = [n for n in available_nodes 
                                if n['cost_method'] in ['fixed', 'monthly95']]
                suitable_nodes.sort(key=lambda x: x['unit_price'])
            else:
                # 其他业务可以用type95节点
                suitable_nodes = available_nodes.copy()
                suitable_nodes.sort(key=lambda x: x['unit_price'])
            
            for node in suitable_nodes:
                if allocated_bandwidth >= target_bandwidth:
                    break
                new_allocation[group].append(node)
                allocated_bandwidth += node['bandwidth']
        
        # 处理未分配的节点
        assigned_nodes = set()
        for nodes in new_allocation.values():
            for node in nodes:
                assigned_nodes.add(node['device_uuid'])
        
        remaining_nodes = [n for n in pool if n['device_uuid'] not in assigned_nodes]
        
        # 将剩余节点分配给最需要的组
        for node in remaining_nodes:
            # 找到当前带宽最少的组
            min_group = min(new_allocation.keys(), 
                          key=lambda g: sum(n['bandwidth'] for n in new_allocation[g]))
            new_allocation[min_group].append(node)
        
        config['nodes'] = new_allocation
        return config
    
    def algorithm_3_greedy_profit(self) -> Dict:
        """算法3：贪心收益最大化"""
        self.log("执行算法3：贪心收益最大化")
        
        config = self.load_current_config()
        pool = self.load_resource_pool()
        group_reqs = self.analyze_business_requirements()
        
        new_allocation = {group: [] for group in group_reqs.keys()}
        
        # 为每个节点计算在各组的边际收益
        for node in pool:
            best_group = None
            best_score = -float('inf')
            
            for group, req in group_reqs.items():
                # 收益 = 业务单价 * 节点带宽 - 节点成本 * 节点带宽
                revenue = req['avg_unit_price'] * node['bandwidth']
                cost = node['unit_price'] * node['bandwidth']
                
                # 考虑cost_method的影响
                cost_multiplier = 1.0
                if node['cost_method'] == 'fixed':
                    cost_multiplier = 0.8  # fixed成本相对较低
                elif node['cost_method'] == 'night95':
                    cost_multiplier = 0.6  # 只在晚高峰工作
                elif node['cost_method'] == 'type95':
                    cost_multiplier = 0.9
                
                adjusted_cost = cost * cost_multiplier
                net_profit = revenue - adjusted_cost
                
                # 考虑当前组的带宽需求满足程度
                current_bandwidth = sum(n['bandwidth'] for n in new_allocation[group])
                demand_ratio = current_bandwidth / max(req['max_bandwidth'], 1)
                
                # 如果需求未满足，给予奖励
                if demand_ratio < 1.0:
                    net_profit *= (2.0 - demand_ratio)  # 需求满足度越低，奖励越高
                
                if net_profit > best_score:
                    best_score = net_profit
                    best_group = group
            
            if best_group:
                new_allocation[best_group].append(node)
        
        config['nodes'] = new_allocation
        return config
    
    def algorithm_4_hybrid_heuristic(self) -> Dict:
        """算法4：混合启发式算法"""
        self.log("执行算法4：混合启发式算法")
        
        # 先用成本效率做初步分配
        config = self.algorithm_1_cost_efficiency()
        
        # 再用负载均衡进行调整
        group_reqs = self.analyze_business_requirements()
        
        # 检查是否有组带宽不足
        adjustments_made = True
        while adjustments_made:
            adjustments_made = False
            
            for group, req in group_reqs.items():
                current_bandwidth = sum(n['bandwidth'] for n in config['nodes'][group])
                if current_bandwidth < req['max_bandwidth'] * 1.1:
                    # 从其他组借用节点
                    for other_group in config['nodes']:
                        if other_group == group:
                            continue
                        
                        other_bandwidth = sum(n['bandwidth'] for n in config['nodes'][other_group])
                        other_req = group_reqs[other_group]['max_bandwidth'] * 1.1
                        
                        if other_bandwidth > other_req:
                            # 找到最适合转移的节点
                            surplus_nodes = config['nodes'][other_group]
                            if surplus_nodes:
                                # 选择成本效率最差的节点转移
                                node_to_move = max(surplus_nodes, 
                                                 key=lambda x: x['unit_price'] / x['bandwidth'])
                                config['nodes'][other_group].remove(node_to_move)
                                config['nodes'][group].append(node_to_move)
                                adjustments_made = True
                                break
                    
                    if adjustments_made:
                        break
        
        return config
    
    def algorithm_5_random_optimization(self) -> Dict:
        """算法5：随机优化（简化版模拟退火）"""
        self.log("执行算法5：随机优化")
        
        # 从当前最好的配置开始
        if self.results:
            best_result = max(self.results, key=lambda x: x['profit'])
            if 'config' in best_result:
                current_config = best_result['config']
            else:
                current_config = self.load_current_config()
        else:
            current_config = self.load_current_config()
        
        best_config = copy.deepcopy(current_config)
        
        # 进行多次随机调整
        for iteration in range(5):  # 限制迭代次数以控制时间
            # 随机选择两个组
            groups = list(current_config['nodes'].keys())
            if len(groups) < 2:
                break
                
            group1, group2 = random.sample(groups, 2)
            
            # 随机交换一些节点
            if current_config['nodes'][group1] and current_config['nodes'][group2]:
                node1 = random.choice(current_config['nodes'][group1])
                node2 = random.choice(current_config['nodes'][group2])
                
                # 创建新配置
                new_config = copy.deepcopy(current_config)
                new_config['nodes'][group1].remove(node1)
                new_config['nodes'][group2].remove(node2)
                new_config['nodes'][group1].append(node2)
                new_config['nodes'][group2].append(node1)
                
                current_config = new_config
        
        return current_config
    
    def test_algorithm(self, algorithm_func, algorithm_name: str):
        """测试单个算法"""
        start_time = time.time()
        
        # 备份当前配置
        backup_file = self.backup_config(algorithm_name)
        
        try:
            # 生成新配置
            new_config = algorithm_func()
            self.save_config(new_config)
            
            # 测试配置
            profit, success = self.run_main_and_get_profit()
            
            execution_time = time.time() - start_time
            
            result = {
                'algorithm': algorithm_name,
                'profit': profit if success else 0,
                'success': success,
                'execution_time': execution_time,
                'config': copy.deepcopy(new_config) if success else None,
                'backup_file': backup_file
            }
            
            self.results.append(result)
            
            if success:
                self.log(f"{algorithm_name} 完成 - 利润: {profit:.2f}, 耗时: {execution_time/60:.1f}分钟")
            else:
                self.log(f"{algorithm_name} 失败 - 耗时: {execution_time/60:.1f}分钟")
                
        except Exception as e:
            self.log(f"{algorithm_name} 执行异常: {str(e)}")
            result = {
                'algorithm': algorithm_name,
                'profit': 0,
                'success': False,
                'execution_time': time.time() - start_time,
                'error': str(e),
                'backup_file': backup_file
            }
            self.results.append(result)
    
    def generate_report(self):
        """生成优化报告"""
        report = []
        report.append("# CDN节点分配优化报告\n")
        
        # 执行摘要
        total_time = (time.time() - self.start_time) / 60
        successful_results = [r for r in self.results if r['success']]
        
        if successful_results:
            best_result = max(successful_results, key=lambda x: x['profit'])
            improvement = ((best_result['profit'] - self.baseline_profit) / abs(self.baseline_profit) * 100) if self.baseline_profit else 0
        else:
            best_result = None
            improvement = 0
        
        report.append("## 执行摘要")
        report.append(f"- 基准利润：{self.baseline_profit:.2f}" if self.baseline_profit else "- 基准利润：未获取")
        report.append(f"- 最优方案利润：{best_result['profit']:.2f}（提升{improvement:.1f}%）" if best_result else "- 最优方案：无成功方案")
        report.append(f"- 尝试算法数量：{len(self.results)}")
        report.append(f"- 总执行时间：{total_time:.1f}分钟\n")
        
        # 算法性能对比
        report.append("## 算法性能对比")
        report.append("| 算法 | 利润值 | 相对基准提升 | 执行时间 | 状态 |")
        report.append("|------|--------|-------------|----------|------|")
        
        if self.baseline_profit:
            report.append(f"| 基准配置 | {self.baseline_profit:.2f} | 0% | - | 基准 |")
        
        for result in self.results:
            if result['success']:
                improvement = ((result['profit'] - self.baseline_profit) / abs(self.baseline_profit) * 100) if self.baseline_profit else 0
                status = "成功"
            else:
                improvement = 0
                status = "失败"
            
            report.append(f"| {result['algorithm']} | {result['profit']:.2f} | {improvement:+.1f}% | {result['execution_time']/60:.1f}分钟 | {status} |")
        
        report.append("")
        
        # 最优方案分析
        if best_result:
            report.append("## 最优方案分析")
            report.append(f"- 最优算法：{best_result['algorithm']}")
            report.append(f"- 利润提升：{improvement:.1f}%")
            report.append(f"- 配置文件：{best_result.get('backup_file', '未保存')}")
            
            # 分析节点分配
            if 'config' in best_result and best_result['config']:
                config = best_result['config']
                report.append("\n### 节点分配详情")
                for group, nodes in config['nodes'].items():
                    total_bandwidth = sum(n['bandwidth'] for n in nodes)
                    avg_price = np.mean([n['unit_price'] for n in nodes])
                    report.append(f"- {group}: {len(nodes)}个节点, 总带宽: {total_bandwidth:.0f}, 平均单价: {avg_price:.2f}")
        
        # 推荐实施方案
        report.append("\n## 推荐实施方案")
        if best_result:
            report.append(f"建议采用{best_result['algorithm']}生成的配置方案。")
            report.append("实施步骤：")
            report.append("1. 备份当前settings.json")
            report.append("2. 应用最优配置")
            report.append("3. 执行测试验证")
            report.append("4. 监控系统性能")
        else:
            report.append("未找到成功的优化方案，建议：")
            report.append("1. 检查资源池配置")
            report.append("2. 调整业务需求参数")
            report.append("3. 增加节点资源")
        
        return "\n".join(report)
    
    def run_optimization(self):
        """运行完整优化流程"""
        self.log("开始CDN节点分配优化")
        
        # 第一阶段：获取基准
        self.log("第一阶段：获取基准利润")
        self.backup_config("baseline")
        profit, success = self.run_main_and_get_profit()
        if success:
            self.baseline_profit = profit
            self.log(f"基准利润：{profit:.2f}")
        else:
            self.log("无法获取基准利润，继续优化流程")
        
        # 第二阶段：算法测试
        self.log("第二阶段：执行优化算法")
        
        algorithms = [
            (self.algorithm_1_cost_efficiency, "成本效率优先"),
            (self.algorithm_2_load_balance, "负载均衡优化"),
            (self.algorithm_3_greedy_profit, "贪心收益最大化"),
            (self.algorithm_4_hybrid_heuristic, "混合启发式"),
            (self.algorithm_5_random_optimization, "随机优化")
        ]
        
        for algo_func, algo_name in algorithms:
            # 检查时间限制
            elapsed = time.time() - self.start_time
            if elapsed > self.max_runtime:
                self.log("达到时间限制，停止优化")
                break
            
            self.test_algorithm(algo_func, algo_name)
        
        # 第三阶段：应用最优配置
        successful_results = [r for r in self.results if r['success']]
        if successful_results:
            best_result = max(successful_results, key=lambda x: x['profit'])
            self.log(f"应用最优配置：{best_result['algorithm']}")
            if 'config' in best_result and best_result['config']:
                self.save_config(best_result['config'])
        
        # 第四阶段：生成报告
        self.log("第四阶段：生成优化报告")
        report = self.generate_report()
        
        with open('optimization_report.md', 'w', encoding='utf-8') as f:
            f.write(report)
        
        self.log("优化完成！报告已保存到 optimization_report.md")
        print("\n" + "="*60)
        print(report)
        print("="*60)

if __name__ == "__main__":
    optimizer = CDNOptimizer()
    optimizer.run_optimization() 