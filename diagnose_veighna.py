"""
诊断VeighNa Trader的数据服务配置问题
"""

import sys
import os
from pathlib import Path

print("=" * 70)
print("VeighNa数据服务配置诊断")
print("=" * 70)

# 1. 检查Python路径
print("\n1. Python可执行文件:")
print(f"   {sys.executable}")

# 2. 检查site-packages路径
print("\n2. site-packages路径:")
for path in sys.path:
    if 'site-packages' in path:
        print(f"   {path}")

# 3. 检查vnpy_akshare是否安装
print("\n3. vnpy_akshare安装状态:")
try:
    import vnpy_akshare
    print(f"   ✓ 已安装")
    print(f"   版本: {vnpy_akshare.__version__}")
    print(f"   路径: {vnpy_akshare.__file__}")
except ImportError as e:
    print(f"   ✗ 未安装或导入失败: {e}")

# 4. 检查Datafeed导出
print("\n4. Datafeed类导出:")
try:
    from vnpy_akshare import Datafeed
    print(f"   ✓ Datafeed类已导出")
    print(f"   类型: {Datafeed}")
except ImportError as e:
    print(f"   ✗ Datafeed类导出失败: {e}")

# 5. 检查VeighNa配置
print("\n5. VeighNa配置:")
try:
    from vnpy.trader.setting import SETTINGS
    datafeed_name = SETTINGS.get("datafeed.name", "未设置")
    print(f"   datafeed.name = '{datafeed_name}'")
    
    # 检查配置文件位置
    home = Path.home()
    config_file = home / ".vntrader" / "vt_setting.json"
    if config_file.exists():
        print(f"   配置文件: {config_file}")
        print(f"   配置文件存在: ✓")
    else:
        print(f"   配置文件: {config_file}")
        print(f"   配置文件存在: ✗")
except Exception as e:
    print(f"   检查配置失败: {e}")

# 6. 模拟VeighNa的导入过程
print("\n6. 模拟VeighNa导入数据服务:")
try:
    from importlib import import_module
    module_name = f"vnpy_{datafeed_name}"
    print(f"   尝试导入模块: {module_name}")
    
    module = import_module(module_name)
    print(f"   ✓ 模块导入成功")
    print(f"   模块路径: {module.__file__}")
    
    # 检查是否有Datafeed属性
    if hasattr(module, 'Datafeed'):
        print(f"   ✓ 模块包含Datafeed属性")
        DatafeedClass = module.Datafeed
        print(f"   Datafeed类型: {DatafeedClass}")
        
        # 尝试实例化
        try:
            instance = DatafeedClass()
            print(f"   ✓ Datafeed实例创建成功")
            print(f"   实例类型: {type(instance).__name__}")
        except Exception as e:
            print(f"   ✗ Datafeed实例创建失败: {e}")
    else:
        print(f"   ✗ 模块不包含Datafeed属性")
        print(f"   模块属性: {[attr for attr in dir(module) if not attr.startswith('_')]}")
        
except ModuleNotFoundError as e:
    print(f"   ✗ 模块导入失败: {e}")
except Exception as e:
    print(f"   ✗ 发生错误: {e}")
    import traceback
    traceback.print_exc()

# 7. 测试get_datafeed函数
print("\n7. 测试get_datafeed函数:")
try:
    # 重置全局变量
    import vnpy.trader.datafeed as df_module
    df_module.datafeed = None
    
    from vnpy.trader.datafeed import get_datafeed
    datafeed = get_datafeed()
    print(f"   返回类型: {type(datafeed).__name__}")
    print(f"   模块路径: {type(datafeed).__module__}")
    
    if type(datafeed).__name__ == 'BaseDatafeed':
        print(f"   ⚠️ 警告: 返回的是BaseDatafeed基类,说明akshare未被正确加载!")
    elif type(datafeed).__name__ == 'AkShareDatafeed':
        print(f"   ✓ 正确返回AkShareDatafeed")
    
except Exception as e:
    print(f"   ✗ get_datafeed调用失败: {e}")

print("\n" + "=" * 70)
print("诊断完成")
print("=" * 70)
