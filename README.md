# ECDN 资源分配优化系统

一个基于Python的边缘内容分发网络(ECDN)节点资源分配与优化系统，支持多运营商、多业务场景下的智能资源调度和成本优化。

## 📋 项目简介

本系统旨在解决ECDN场景下的资源分配优化问题，通过模拟真实的CDN工作流程，为不同业务分配最优的节点资源，以实现成本效益的最大化。

### 核心功能
- 🚀 **智能资源分配**: 基于业务需求和节点特性进行智能匹配
- 📊 **多算法优化**: 提供5种不同的优化算法供选择
- 💰 **成本效益分析**: 精确计算各种成本模型下的收益
- 🔄 **实时流量模拟**: 模拟真实业务的流量波动
- ⚡ **并发处理**: 多进程并发提升计算效率

## 🏗️ 系统架构

```
ecdn/
├── main.py                    # 主模拟程序
├── optimization_engine.py     # 优化算法引擎
├── business.py               # 业务逻辑处理
├── node.py                   # CDN节点管理
├── hash_ring.py              # 一致性哈希环
├── request_handler.py        # 请求处理器
├── run_optimization.py       # 优化执行脚本
├── settings.json             # 系统配置文件
├── optimization_report.md    # 优化报告输出文件（运行后生成）
├── data/                     # 数据目录
│   ├── json/                # 配置和资源池数据
│   └── bs_bw/               # 运营商带宽数据
└── util/                     # 工具模块
    ├── entity.py            # 数据实体定义
    └── tool.py              # 工具函数
```

## 🔧 技术栈

- **编程语言**: Python 3.7+
- **核心依赖**: 
  - `pandas`: 数据处理和分析
  - `numpy`: 数值计算
  - `tqdm`: 进度条显示
  - `flask`: Web服务框架
  - `xxhash`: 高性能哈希算法
  - `matplotlib`: 数据可视化

## 📦 安装说明

### 环境要求
- Python 3.7 或更高版本
- 推荐8GB+内存（支持多进程并发）
- 支持Windows/Linux/macOS

### 快速安装

1. **克隆项目**
```bash
git clone https://github.com/Haoxi2002/ECDN.git
cd ecdn
```

2. **安装依赖**
```bash
pip install -r requirements.txt
```

3. **准备数据**
```bash
# 确保data目录下有必要的业务流量数据
# 确保根目录下有初始的setting.json资源配置文件
```

## 🚀 使用方法

### 基础模拟运行

1. **配置系统参数**
   编辑 `settings.json` 文件，配置节点和业务信息：
   ```json
   {
     "nodes": {
       "group_name": [
         {
           "device_uuid": "节点UUID",
           "unit_price": 单价,
           "bandwidth": 带宽容量,
           "isp": "运营商",
           "cost_method": "计费方式",
           "cache": 缓存大小
         }
       ]
     },
     "businesses": [
       {
         "app_id": "业务ID",
         "unit_price": 单价,
         "cost_method": "计费方式",
         "url_num": URL数量,
         "wave_file": "流量数据文件"
       }
     ]
   }
   ```

2. **运行基础模拟**
   ```bash
   python main.py
   ```

### 优化算法运行

启动完整的优化流程：
```bash
python run_optimization.py
```

该脚本将按顺序执行以下优化算法：
- **算法1**: 成本效率优化
- **算法2**: 负载均衡优化  
- **算法3**: 贪心利润优化
- **算法4**: 混合启发式优化
- **算法5**: 随机优化

**执行流程**:
1. **获取基准**: 测试当前配置的利润表现
2. **算法测试**: 依次执行5种优化算法
3. **应用最优**: 自动应用利润最高的配置
4. **生成报告**: 输出详细的优化分析报告

**预计时间**: 30-60分钟（根据数据规模和系统性能）

详细的算法说明参见下方[算法详解](#-算法详解)章节。

### 自定义优化

如需使用特定的配置文件：
```bash
python main.py settings_custom.json
```

## 🧠 算法详解

本系统提供5种不同的优化算法，每种算法都有其独特的特点和适用场景：

### 算法1：成本效率优先分配
**核心思想**: 优先选择成本效益比最好的节点，实现成本最优化。

**实现策略**:
- 计算每个节点的成本效率比：`cost_efficiency = unit_price / bandwidth`
- 按成本效率排序，优先选择低成本高带宽的节点
- 按业务组收益排序，高收益业务优先获得资源
- 保证每个组都有基本带宽需求（120%余量）

**适用场景**: 成本敏感型场景，追求最大化成本效益比。

### 算法2：负载均衡优化
**核心思想**: 按需求比例均衡分配资源，避免资源过度集中。

**实现策略**:
- 计算各业务组的带宽需求比例
- 按比例分配节点资源，确保负载均衡
- 为高流量业务（快手、百度）优先选择`fixed`和`monthly95`计费节点
- 将剩余节点分配给当前带宽最少的组

**适用场景**: 追求系统稳定性，避免某组资源不足或过剩。

### 算法3：贪心收益最大化
**核心思想**: 为每个节点找到能产生最大收益的业务组。

**实现策略**:
- 计算节点在各组的边际收益：`收益 = 业务单价 × 节点带宽 - 节点成本 × 节点带宽`
- 考虑计费方式的成本调整：
  - `fixed`: 成本系数 0.8（相对较低）
  - `night95`: 成本系数 0.6（仅晚高峰工作）
  - `type95`: 成本系数 0.9
- 根据组的带宽满足程度给予奖励，优先满足需求不足的组

**适用场景**: 追求最大利润，适合收益导向的业务模式。

### 算法4：混合启发式算法
**核心思想**: 结合多种策略的混合优化，兼顾成本和负载均衡。

**实现策略**:
- 第一阶段：使用成本效率算法做初步分配
- 第二阶段：使用负载均衡策略进行调整
- 迭代优化：检查带宽不足的组，从有余量的组中借用节点
- 动态调整直到各组资源分配相对合理

**适用场景**: 平衡多个目标，适合大多数实际应用场景。

### 算法5：随机优化（模拟退火）
**核心思想**: 基于当前最优配置进行随机扰动，跳出局部最优。

**实现策略**:
- 从当前最优配置开始
- 随机选择两个业务组
- 随机交换它们之间的节点
- 进行多次迭代寻找更优解

**适用场景**: 用于精细调优，或当其他算法陷入局部最优时使用。

## 🛠️ 开发指南：如何添加新算法

如果您想要扩展系统，添加自己的优化算法，可以按照以下步骤进行：

### 步骤1：实现算法方法

在 `optimization_engine.py` 的 `CDNOptimizer` 类中添加新的算法方法：

```python
def algorithm_6_your_algorithm(self) -> Dict:
    """算法6：您的自定义算法"""
    self.log("执行算法6：您的自定义算法")
    
    # 加载必要的数据
    config = self.load_current_config()
    pool = self.load_resource_pool()
    group_reqs = self.analyze_business_requirements()
    
    # 创建新的分配字典
    new_allocation = {group: [] for group in group_reqs.keys()}
    
    # ==========================================
    # 在这里实现您的算法逻辑
    # ==========================================
    
    # 示例：您的算法实现
    for node in pool:
        # 根据您的策略选择最佳组
        best_group = your_selection_logic(node, group_reqs, new_allocation)
        new_allocation[best_group].append(node)
    
    # 更新配置并返回
    config['nodes'] = new_allocation
    return config
```

### 步骤2：注册算法到执行列表

在 `run_optimization` 方法中的 `algorithms` 列表中添加您的算法：

```python
algorithms = [
    (self.algorithm_1_cost_efficiency, "成本效率优先"),
    (self.algorithm_2_load_balance, "负载均衡优化"),
    (self.algorithm_3_greedy_profit, "贪心收益最大化"),
    (self.algorithm_4_hybrid_heuristic, "混合启发式"),
    (self.algorithm_5_random_optimization, "随机优化"),
    (self.algorithm_6_your_algorithm, "您的自定义算法"),  # 新增
]
```

### 步骤3：算法实现要点

#### 必须遵循的接口规范：
- **输入**: 无参数（通过类方法获取数据）
- **输出**: 返回包含 `nodes` 字段的配置字典
- **格式**: `config['nodes'] = {group_name: [node_list]}`

#### 可用的数据源：
```python
# 当前配置（包含现有节点分配）
config = self.load_current_config()

# 可用节点池
pool = self.load_resource_pool()

# 业务组需求分析
group_reqs = self.analyze_business_requirements()
# group_reqs[group_name] = {
#     'max_bandwidth': 最大带宽需求,
#     'avg_bandwidth': 平均带宽需求,
#     'avg_unit_price': 平均业务单价
# }
```

### 步骤4：算法测试

创建测试脚本验证您的算法：

```python
# test_new_algorithm.py
from optimization_engine import CDNOptimizer

def test_algorithm_6():
    optimizer = CDNOptimizer()
    
    # 测试单个算法
    optimizer.test_algorithm(
        optimizer.algorithm_6_your_algorithm, 
        "您的自定义算法"
    )
    
    # 查看结果
    if optimizer.results:
        result = optimizer.results[-1]
        print(f"算法执行{'成功' if result['success'] else '失败'}")
        print(f"利润值: {result['profit']}")

if __name__ == "__main__":
    test_algorithm_6()
```

通过以上步骤，您可以轻松地为系统添加新的优化算法，并与现有算法进行性能对比。

## 🔨 配置说明

### 节点配置
- `device_uuid`: 节点唯一标识
- `unit_price`: 节点单位价格
- `bandwidth`: 节点带宽容量(Mbps)
- `isp`: 运营商类型
- `cost_method`: 计费方式(fixed/type95/night95)
- `cache`: 缓存容量(GB)

### 业务配置
- `app_id`: 业务应用ID
- `unit_price`: 业务单位价格
- `cost_method`: 计费方式
- `url_num`: URL数量
- `wave_file`: 对应的流量波动数据文件

### 计费方式说明
- `fixed`: 固定计费
- `type95`: 日95计费
- `night95`: 晚高峰95计费
- `monthly95`: 月95计费

## 📈 结果分析

运行完成后，系统将生成详细的优化报告文件：

### 主要输出文件
- **optimization_report.md**: 完整的优化分析报告
- **settings_backup_*.json**: 各算法的配置备份文件
- **终端输出**: 实时的执行进度和结果摘要

### 报告内容包括
- **执行摘要**: 基准利润、最优方案、算法数量、总执行时间
- **算法性能对比**: 各算法的利润值、相对提升、执行时间对比表
- **最优方案分析**: 最佳算法详情、节点分配情况、带宽分布
- **推荐实施方案**: 具体的部署建议和实施步骤

### 性能指标说明
- **利润值**: 各算法运行后的总利润（收益-成本）
- **相对基准提升**: 相对于原始配置的利润提升百分比
- **执行时间**: 单个算法的运行时间
- **成功率**: 算法是否成功执行并返回有效结果

## 🔍 调试和监控

### 日志输出
系统提供详细的运行日志，包括：
- 处理进度提示
- 性能指标统计
- 异常信息记录

### 性能调优
- 调整进程数：修改`main.py`中的`n_processes`参数
- 内存优化：调整批处理大小`batch_size`
- 超时设置：修改`optimization_engine.py`中的`max_runtime`
- 防止未处理请求：修改`business.py`中的`scale_size`
- 模拟速度：修改`business.py`和`node.py`中的`content_size`

## 🐛 常见问题

**Q: 运行时出现内存不足错误？**
A: 减少进程数或批处理大小，确保系统有足够的可用内存。

**Q: 业务数据文件缺失？**
A: 确保`data/bs_bw/`目录下包含所有必要的业务CSV文件。

**Q: 优化时间过长？**
A: 可以调整`max_runtime`参数或减少时间步长来加快处理速度。

**Q: 某个算法执行失败？**
A: 检查系统资源，确保有足够的节点满足业务需求，必要时增加资源池中的节点数量。

**Q: 优化结果不理想？**
A: 检查业务数据和节点配置的合理性，尝试调整业务组分配或增加优质节点。

## 📞 联系方式

如有问题或建议，请通过以下方式联系：
- 提交GitHub Issue
- 发送邮件至项目维护者

---

**注意**: 本系统为研究和优化目的设计，请根据实际业务需求进行配置和使用。 