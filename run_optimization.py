#!/usr/bin/env python3
"""
CDN节点分配优化执行脚本
使用方法：python run_optimization.py
"""

import sys
import os
from optimization_engine import CDNOptimizer

def main():
    print("CDN节点分配优化系统")
    print("="*50)
    print("预计执行时间：30-60分钟")
    print("这将会多次执行main.py，请确保系统资源充足。")
    
    # 开始优化
    try:
        optimizer = CDNOptimizer()
        optimizer.run_optimization()
        
        print("\n优化成功完成！")
        print("请查看以下文件：")
        print("- optimization_report.md: 详细优化报告")
        print("- settings.json: 最优配置（已自动应用）")
        print("- settings_backup_*: 各种配置备份")
        
    except KeyboardInterrupt:
        print("\n优化被用户中断。")
        sys.exit(1)
    except Exception as e:
        print(f"\n优化过程中发生错误：{e}")
        print("请检查错误信息并重试。")
        sys.exit(1)

if __name__ == "__main__":
    main() 