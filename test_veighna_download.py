"""
测试VeighNa中vnpy_akshare的数据下载功能
"""

from datetime import datetime
from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.datafeed import get_datafeed
from vnpy.trader.object import HistoryRequest
from vnpy.trader.setting import SETTINGS


def check_config():
    """检查当前配置"""
    print("=" * 70)
    print("步骤1: 检查VeighNa数据源配置")
    print("=" * 70)
    
    datafeed_name = SETTINGS.get("datafeed.name", "未设置")
    print(f"当前数据源: {datafeed_name}")
    
    if datafeed_name != "akshare":
        print("\n⚠️  警告: 当前数据源不是akshare!")
        print("\n请修改VeighNa配置文件 vt_setting.json:")
        print('  "datafeed.name": "akshare"')
        print("\n或者在代码中设置:")
        print('  from vnpy.trader.setting import SETTINGS')
        print('  SETTINGS["datafeed.name"] = "akshare"')
        print("\n是否临时切换到akshare进行测试? (y/n): ", end="")
        choice = input().strip().lower()
        if choice == 'y':
            SETTINGS["datafeed.name"] = "akshare"
            SETTINGS["datafeed.username"] = ""
            SETTINGS["datafeed.password"] = ""
            print("✓ 已临时切换到akshare数据源\n")
        else:
            print("\n请使用当前配置继续测试...\n")
    else:
        print("✓ 数据源配置正确\n")


def test_stock_data():
    """测试股票数据下载"""
    print("=" * 70)
    print("步骤2: 测试股票数据下载 - 贵州茅台(600519.SH)")
    print("=" * 70)
    
    try:
        # 获取数据服务实例
        datafeed = get_datafeed()
        print(f"✓ 数据服务实例: {type(datafeed).__name__}")
        
        # 创建历史数据请求
        req = HistoryRequest(
            symbol="600519",
            exchange=Exchange.SSE,
            start=datetime(2024, 11, 1),
            end=datetime(2024, 11, 20),
            interval=Interval.DAILY
        )
        
        print(f"\n请求参数:")
        print(f"  合约: {req.symbol}.{req.exchange.value}")
        print(f"  周期: {req.interval.value}")
        print(f"  时间: {req.start.date()} ~ {req.end.date()}")
        
        # 查询数据
        print("\n正在下载数据...")
        bars = datafeed.query_bar_history(req)
        
        if bars:
            print(f"\n✓ 成功下载 {len(bars)} 条K线数据!")
            print("\n前3条数据:")
            for i, bar in enumerate(bars[:3], 1):
                print(f"  {i}. {bar.datetime.date()} | "
                      f"开:{bar.open_price:.2f} 高:{bar.high_price:.2f} "
                      f"低:{bar.low_price:.2f} 收:{bar.close_price:.2f} "
                      f"量:{bar.volume}")
            
            print(f"\n后3条数据:")
            for i, bar in enumerate(bars[-3:], len(bars)-2):
                print(f"  {i}. {bar.datetime.date()} | "
                      f"开:{bar.open_price:.2f} 高:{bar.high_price:.2f} "
                      f"低:{bar.low_price:.2f} 收:{bar.close_price:.2f} "
                      f"量:{bar.volume}")
            
            return True
        else:
            print("\n✗ 未获取到数据")
            return False
            
    except Exception as e:
        print(f"\n✗ 下载失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_future_data():
    """测试期货数据下载"""
    print("\n" + "=" * 70)
    print("步骤3: 测试期货数据下载 - 螺纹钢(rb2405.SHFE)")
    print("=" * 70)
    
    try:
        # 获取数据服务实例
        datafeed = get_datafeed()
        
        # 创建历史数据请求
        req = HistoryRequest(
            symbol="rb2405",
            exchange=Exchange.SHFE,
            start=datetime(2024, 1, 1),
            end=datetime(2024, 1, 31),
            interval=Interval.DAILY
        )
        
        print(f"\n请求参数:")
        print(f"  合约: {req.symbol}.{req.exchange.value}")
        print(f"  周期: {req.interval.value}")
        print(f"  时间: {req.start.date()} ~ {req.end.date()}")
        
        # 查询数据
        print("\n正在下载数据...")
        bars = datafeed.query_bar_history(req)
        
        if bars:
            print(f"\n✓ 成功下载 {len(bars)} 条K线数据!")
            print("\n前3条数据:")
            for i, bar in enumerate(bars[:3], 1):
                print(f"  {i}. {bar.datetime.date()} | "
                      f"开:{bar.open_price:.2f} 高:{bar.high_price:.2f} "
                      f"低:{bar.low_price:.2f} 收:{bar.close_price:.2f} "
                      f"量:{bar.volume} 持仓:{bar.open_interest}")
            
            return True
        else:
            print("\n✗ 未获取到数据")
            return False
            
    except Exception as e:
        print(f"\n✗ 下载失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主函数"""
    print("\n" + "🚀" * 35)
    print(" VeighNa + vnpy_akshare 数据下载测试")
    print("🚀" * 35 + "\n")
    
    # 步骤1: 检查配置
    check_config()
    
    # 步骤2: 测试股票数据
    stock_success = test_stock_data()
    
    # 步骤3: 测试期货数据
    future_success = test_future_data()
    
    # 总结
    print("\n" + "=" * 70)
    print("测试总结")
    print("=" * 70)
    
    if stock_success:
        print("✓ 股票数据下载: 成功")
    else:
        print("✗ 股票数据下载: 失败")
    
    if future_success:
        print("✓ 期货数据下载: 成功")
    else:
        print("✗ 期货数据下载: 失败")
    
    if stock_success and future_success:
        print("\n🎉 所有测试通过!vnpy_akshare可以正常使用了!")
    else:
        print("\n⚠️  部分测试失败,请检查配置和网络连接")
    
    print("=" * 70)


if __name__ == "__main__":
    main()
