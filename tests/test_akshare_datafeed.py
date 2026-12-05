import unittest

from vnpy_akshare.akshare_datafeed import to_ak_symbol, to_czce_candidates
from vnpy.trader.constant import Exchange


class TestToAkSymbol(unittest.TestCase):
    """测试合约代码转换功能"""

    # 股票
    def test_stock(self) -> None:
        """测试股票代码转换"""
        self.assertEqual(to_ak_symbol('600519', Exchange.SSE), "sh600519")  # 沪市
        self.assertEqual(to_ak_symbol('300750', Exchange.SZSE), "sz300750")  # 深市
        self.assertEqual(to_ak_symbol('430047', Exchange.BSE), "bj430047")  # 北交所

    # 期货 - 上期所
    def test_future_shfe(self) -> None:
        """测试上期所期货代码转换"""
        self.assertEqual(to_ak_symbol('rb2405', Exchange.SHFE), "RB2405")  # 螺纹钢
        self.assertEqual(to_ak_symbol('au2406', Exchange.SHFE), "AU2406")  # 黄金

    # 期货 - 大商所
    def test_future_dce(self) -> None:
        """测试大商所期货代码转换"""
        self.assertEqual(to_ak_symbol('i2405', Exchange.DCE), "I2405")  # 铁矿石
        self.assertEqual(to_ak_symbol('m2405', Exchange.DCE), "M2405")  # 豆粕

    # 期货 - 郑商所(三位代码转四位年份)
    def test_future_czce(self) -> None:
        """测试郑商所期货代码转换"""
        self.assertEqual(to_ak_symbol('SR401', Exchange.CZCE), "SR2401")  # 白糖
        self.assertEqual(to_ak_symbol('CF401', Exchange.CZCE), "CF2401")  # 棉花

    # 期货 - 中金所
    def test_future_cffex(self) -> None:
        """测试中金所期货代码转换"""
        self.assertEqual(to_ak_symbol('IF2401', Exchange.CFFEX), "IF2401")  # 股指期货
        self.assertEqual(to_ak_symbol('IC2401', Exchange.CFFEX), "IC2401")  # 中证500

    # 期货 - 能源中心
    def test_future_ine(self) -> None:
        """测试能源中心期货代码转换"""
        self.assertEqual(to_ak_symbol('sc2401', Exchange.INE), "SC2401")  # 原油

    # 期货 - 不支持的交易所
    def test_unsupported_exchange(self) -> None:
        """测试不支持的交易所"""
        self.assertIsNone(to_ak_symbol('AAPL', Exchange.NASDAQ))


class TestToCzceCandidates(unittest.TestCase):
    """测试郑商所候选代码生成"""

    def test_three_digit_symbol(self) -> None:
        """测试三位代码的候选列表"""
        self.assertEqual(to_czce_candidates("SR401"), ["SR2401", "SR1401"])
        self.assertEqual(to_czce_candidates("CF501"), ["CF2501", "CF1501"])

    def test_nine_year_ambiguity(self) -> None:
        """测试年份个位为9时的候选顺序"""
        self.assertEqual(to_czce_candidates("SR901"), ["SR2901", "SR1901"])

    def test_four_digit_symbol(self) -> None:
        """测试已经是四位年份的代码"""
        self.assertEqual(to_czce_candidates("SR2401"), ["SR2401"])


if __name__ == '__main__':
    unittest.main()
