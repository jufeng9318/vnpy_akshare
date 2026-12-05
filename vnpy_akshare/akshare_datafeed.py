"""
AkShare数据服务接口实现
"""

from datetime import datetime, timedelta
from collections.abc import Callable
from typing import Dict, List

import pandas as pd
from pandas import DataFrame

import akshare as ak

from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.datafeed import BaseDatafeed
from vnpy.trader.object import BarData, HistoryRequest
from vnpy.trader.utility import ZoneInfo, round_to


# 中国上海时区
CHINA_TZ = ZoneInfo("Asia/Shanghai")

# 股票支持列表
STOCK_LIST: List[Exchange] = [
    Exchange.SSE,
    Exchange.SZSE,
    Exchange.BSE,
]

# 期货支持列表
FUTURE_LIST: List[Exchange] = [
    Exchange.CFFEX,
    Exchange.SHFE,
    Exchange.CZCE,
    Exchange.DCE,
    Exchange.INE,
]

# 交易所映射(新浪财经股票代码前缀)
EXCHANGE_VT2SINA: Dict[Exchange, str] = {
    Exchange.SSE: "sh",
    Exchange.SZSE: "sz",
    Exchange.BSE: "bj",
}

# K线周期映射
INTERVAL_VT2AK: Dict[Interval, str] = {
    Interval.MINUTE: "1",
    Interval.HOUR: "60",
    Interval.DAILY: "daily",
}

# 时间调整映射(数据源返回的是K线结束时间,需回退到开始时间)
INTERVAL_ADJUSTMENT_MAP: Dict[Interval, timedelta] = {
    Interval.MINUTE: timedelta(minutes=1),
    Interval.HOUR: timedelta(hours=1),
    Interval.DAILY: timedelta(),
}


def get_akshare_func(*names: str) -> Callable | None:
    """
    获取akshare接口函数,兼容不同版本中的接口命名

    Args:
        names: 接口名列表,按优先级排列

    Returns:
        接口函数,均不存在时返回None
    """
    for name in names:
        func: Callable | None = getattr(ak, name, None)
        if func is not None:
            return func
    return None


def to_czce_candidates(symbol: str) -> List[str]:
    """
    生成郑商所合约代码的新浪财经格式候选列表

    VeighNa中的郑商所合约代码为三位(如SR401),新浪财经使用四位年份(如SR2401)。
    年份个位为9时存在歧义(可能对应2019年或2029年),因此返回两种写法,
    由数据源返回结果决定采用哪一个

    Args:
        symbol: 郑商所合约代码

    Returns:
        候选合约代码列表
    """
    product: str = "".join(char for char in symbol if not char.isdigit())
    digits: str = "".join(char for char in symbol if char.isdigit())

    if len(digits) == 4:
        return [f"{product}{digits}"]

    if len(digits) == 3:
        year_digit: str = digits[0]
        month: str = digits[1:]
        return [f"{product}2{year_digit}{month}", f"{product}1{year_digit}{month}"]

    return [symbol.upper()]


def to_ak_symbol(symbol: str, exchange: Exchange) -> str | None:
    """
    将VeighNa的合约代码转换为AkShare支持的代码格式

    Args:
        symbol: 合约代码(如"600519", "rb2405", "SR401")
        exchange: 交易所枚举

    Returns:
        AkShare格式的合约代码,失败返回None
    """
    # 股票处理
    if exchange in STOCK_LIST:
        return f"{EXCHANGE_VT2SINA[exchange]}{symbol}"

    # 期货处理
    elif exchange in FUTURE_LIST:
        # 郑商所特殊处理: 三位合约代码转四位年份
        if exchange is Exchange.CZCE:
            return to_czce_candidates(symbol)[0]

        return symbol.upper()

    return None


class AkShareDatafeed(BaseDatafeed):
    """AkShare数据服务接口"""

    def __init__(self):
        """"""
        self.inited: bool = False

        # 数据缓存
        self.cache: Dict[str, DataFrame] = {}
        self.cache_timeout: int = 300  # 缓存超时时间(秒)
        self.cache_timestamp: Dict[str, datetime] = {}

    def init(self, output: Callable = print) -> bool:
        """
        初始化数据服务连接

        Args:
            output: 日志输出函数

        Returns:
            初始化是否成功
        """
        if self.inited:
            return True

        try:
            # AkShare无需认证,直接初始化
            output("AkShare数据服务初始化成功")
            self.inited = True
            return True
        except Exception as ex:
            output(f"AkShare数据服务初始化失败: {ex}")
            return False

    def query_bar_history(
        self,
        req: HistoryRequest,
        output: Callable = print
    ) -> list[BarData]:
        """
        查询K线历史数据

        Args:
            req: 历史数据请求对象
            output: 日志输出函数

        Returns:
            K线数据列表,失败返回空列表
        """
        if not self.inited:
            if not self.init(output):
                return []

        symbol: str = req.symbol
        exchange: Exchange = req.exchange
        interval: Interval = req.interval if req.interval is not None else Interval.DAILY
        start: datetime = self._to_naive(req.start)
        end: datetime = self._to_naive(req.end if req.end is not None else datetime.now())

        if interval not in INTERVAL_VT2AK:
            output(f"不支持的K线周期: {interval.value}")
            return []

        # 转换为AkShare代码
        ak_symbol: str | None = to_ak_symbol(symbol, exchange)
        if not ak_symbol:
            output(f"不支持的合约: {symbol}.{exchange.value}")
            return []

        # 检查缓存
        cache_key: str = f"{ak_symbol}_{interval.value}_{start.strftime('%Y%m%d')}_{end.strftime('%Y%m%d')}"
        if cache_key in self.cache:
            cached_time: datetime = self.cache_timestamp.get(cache_key)
            if cached_time and (datetime.now() - cached_time).seconds < self.cache_timeout:
                output(f"使用缓存数据: {cache_key}")
                df: DataFrame = self.cache[cache_key]
                return self._convert_to_bardata(df, symbol, exchange, interval)

        try:
            # 根据类型获取数据
            if exchange in STOCK_LIST:
                df = self._fetch_stock_data(ak_symbol, interval, start, end, output)
            elif exchange in FUTURE_LIST:
                df = self._fetch_future_data(ak_symbol, exchange, interval, start, end, output)
            else:
                output(f"不支持的交易所: {exchange.value}")
                return []

            if df is None or df.empty:
                output(f"未获取到数据: {ak_symbol}")
                return []

            # 存入缓存
            self.cache[cache_key] = df
            self.cache_timestamp[cache_key] = datetime.now()

            # 转换为BarData
            bars: list[BarData] = self._convert_to_bardata(df, symbol, exchange, interval)

            output(f"成功获取 {len(bars)} 条K线数据: {ak_symbol}")
            return bars

        except Exception as ex:
            output(f"查询K线数据失败: {ex}")
            import traceback
            output(traceback.format_exc())
            return []

    def query_tick_history(
        self,
        req: HistoryRequest,
        output: Callable = print
    ) -> list:
        """
        查询Tick历史数据(暂未实现)

        Args:
            req: 历史数据请求对象
            output: 日志输出函数

        Returns:
            Tick数据列表
        """
        output("AkShare暂不支持Tick历史数据查询")
        return []

    def _to_naive(self, dt: datetime) -> datetime:
        """将带时区的时间转换为本地的无时区时间"""
        if dt.tzinfo is None:
            return dt
        return dt.astimezone(CHINA_TZ).replace(tzinfo=None)

    def _fetch_stock_data(
        self,
        symbol: str,
        interval: Interval,
        start: datetime,
        end: datetime,
        output: Callable
    ) -> DataFrame | None:
        """
        获取股票历史数据

        Args:
            symbol: AkShare格式的合约代码(如"sh600519")
            interval: K线周期
            start: 开始时间
            end: 结束时间
            output: 日志输出函数

        Returns:
            原始数据DataFrame
        """
        if interval == Interval.DAILY:
            df: DataFrame | None = self._fetch_stock_daily(symbol, start, end, output)
        else:
            df = self._fetch_stock_minute(symbol, interval, start, end, output)

        if df is None or df.empty:
            return None

        df.sort_values("datetime", inplace=True)
        df.reset_index(drop=True, inplace=True)

        return df

    def _fetch_stock_daily(
        self,
        symbol: str,
        start: datetime,
        end: datetime,
        output: Callable
    ) -> DataFrame | None:
        """获取股票日线数据,优先使用新浪财经,失败后回退到东方财富"""
        start_date: str = start.strftime("%Y%m%d")
        end_date: str = end.strftime("%Y%m%d")

        # 新浪财经: 返回英文列名,数据稳定
        sina_func: Callable | None = get_akshare_func("stock_zh_a_hist_sina")
        if sina_func is not None:
            try:
                df: DataFrame = sina_func(
                    symbol=symbol,
                    period="daily",
                    start_date=start_date,
                    end_date=end_date,
                    adjust=""
                )
                if df is not None and not df.empty:
                    # 注意: 新浪返回的turnover为换手率,成交额为amount
                    df.drop(columns=["outstanding_share", "turnover"], inplace=True, errors="ignore")
                    df.rename(columns={"date": "datetime", "amount": "turnover"}, inplace=True)
                    df = df[["datetime", "open", "high", "low", "close", "volume", "turnover"]]
                    return self._filter_datetime(df, start, end)
            except Exception as ex:
                output(f"新浪财经股票日线数据获取失败: {ex}")

        # 东方财富: 新版接口名为stock_zh_a_hist_em,旧版为stock_zh_a_hist
        em_func: Callable | None = get_akshare_func("stock_zh_a_hist_em", "stock_zh_a_hist")
        if em_func is None:
            output("未找到股票日线数据接口")
            return None

        try:
            df = em_func(
                symbol=symbol[2:],
                period="daily",
                start_date=start_date,
                end_date=end_date,
                adjust=""
            )
        except Exception as ex:
            output(f"东方财富股票日线数据获取失败: {ex}")
            return None

        if df is None or df.empty:
            return None

        df.rename(columns={
            "日期": "datetime",
            "开盘": "open",
            "最高": "high",
            "最低": "low",
            "收盘": "close",
            "成交量": "volume",
            "成交额": "turnover"
        }, inplace=True)

        df = df[["datetime", "open", "high", "low", "close", "volume", "turnover"]]
        return self._filter_datetime(df, start, end)

    def _fetch_stock_minute(
        self,
        symbol: str,
        interval: Interval,
        start: datetime,
        end: datetime,
        output: Callable
    ) -> DataFrame | None:
        """获取股票分钟线数据,优先使用新浪财经,失败后回退到东方财富"""
        period: str = INTERVAL_VT2AK[interval]

        # 新浪财经: 返回day列,数据量约2000根
        sina_func: Callable | None = get_akshare_func("stock_zh_a_hist_min_sina")
        if sina_func is not None:
            try:
                df: DataFrame = sina_func(symbol=symbol, period=period, adjust="")
                if df is not None and not df.empty:
                    df.rename(columns={"day": "datetime", "amount": "turnover"}, inplace=True)
                    df = df[["datetime", "open", "high", "low", "close", "volume", "turnover"]]
                    df = self._filter_datetime(df, start, end)
                    if not df.empty:
                        return df
            except Exception as ex:
                output(f"新浪财经股票分钟线数据获取失败: {ex}")

        # 东方财富
        em_func: Callable | None = get_akshare_func("stock_zh_a_hist_min_em")
        if em_func is None:
            output("未找到股票分钟线数据接口")
            return None

        try:
            df = em_func(
                symbol=symbol[2:],
                start_date=start.strftime("%Y-%m-%d %H:%M:%S"),
                end_date=end.strftime("%Y-%m-%d %H:%M:%S"),
                period=period,
                adjust=""
            )
        except Exception as ex:
            output(f"东方财富股票分钟线数据获取失败: {ex}")
            return None

        if df is None or df.empty:
            return None

        df.rename(columns={
            "时间": "datetime",
            "开盘": "open",
            "最高": "high",
            "最低": "low",
            "收盘": "close",
            "成交量": "volume",
            "成交额": "turnover"
        }, inplace=True)

        df = df[["datetime", "open", "high", "low", "close", "volume", "turnover"]]
        return self._filter_datetime(df, start, end)

    def _fetch_future_data(
        self,
        symbol: str,
        exchange: Exchange,
        interval: Interval,
        start: datetime,
        end: datetime,
        output: Callable
    ) -> DataFrame | None:
        """
        获取期货历史数据

        Args:
            symbol: AkShare格式的合约代码(如"RB2405")
            exchange: 交易所
            interval: K线周期
            start: 开始时间
            end: 结束时间
            output: 日志输出函数

        Returns:
            原始数据DataFrame
        """
        if interval == Interval.DAILY:
            return self._fetch_future_daily(symbol, exchange, start, end, output)

        return self._fetch_future_minute(symbol, exchange, interval, start, end, output)

    def _fetch_future_daily(
        self,
        symbol: str,
        exchange: Exchange,
        start: datetime,
        end: datetime,
        output: Callable
    ) -> DataFrame | None:
        """获取期货日线数据"""
        daily_func: Callable | None = get_akshare_func("futures_zh_daily_sina")
        if daily_func is None:
            output("未找到期货日线数据接口")
            return None

        # 郑商所三位代码存在年份歧义,依次尝试候选代码
        candidates: List[str] = to_czce_candidates(symbol) if exchange is Exchange.CZCE else [symbol]

        for candidate in candidates:
            try:
                df: DataFrame = daily_func(symbol=candidate)
            except Exception as ex:
                output(f"期货日线数据获取失败({candidate}): {ex}")
                continue

            if df is None or df.empty:
                continue

            df.rename(columns={"date": "datetime", "hold": "open_interest"}, inplace=True)
            df = df[["datetime", "open", "high", "low", "close", "volume", "open_interest"]]
            df = self._filter_datetime(df, start, end)
            if df.empty:
                continue

            return df

        return None

    def _fetch_future_minute(
        self,
        symbol: str,
        exchange: Exchange,
        interval: Interval,
        start: datetime,
        end: datetime,
        output: Callable
    ) -> DataFrame | None:
        """获取期货分钟线数据"""
        period: str = INTERVAL_VT2AK[interval]

        # 新版接口名为futures_zh_min_sina,旧版为futures_zh_minute_sina
        min_func: Callable | None = get_akshare_func("futures_zh_min_sina", "futures_zh_minute_sina")
        if min_func is None:
            output("未找到期货分钟线数据接口")
            return None

        candidates: List[str] = to_czce_candidates(symbol) if exchange is Exchange.CZCE else [symbol]

        for candidate in candidates:
            try:
                df: DataFrame = min_func(symbol=candidate, period=period)
            except Exception as ex:
                output(f"期货分钟线数据获取失败({candidate}): {ex}")
                continue

            if df is None or df.empty:
                continue

            df.rename(columns={"hold": "open_interest"}, inplace=True)
            df = df[["datetime", "open", "high", "low", "close", "volume", "open_interest"]]
            df = self._filter_datetime(df, start, end)
            if df.empty:
                continue

            return df

        return None

    def _filter_datetime(self, df: DataFrame, start: datetime, end: datetime) -> DataFrame:
        """按时间范围过滤数据"""
        df["datetime"] = pd.to_datetime(df["datetime"])
        mask = (df["datetime"] >= start) & (df["datetime"] <= end)
        return df.loc[mask].copy()

    def _convert_to_bardata(
        self,
        df: DataFrame,
        symbol: str,
        exchange: Exchange,
        interval: Interval
    ) -> list[BarData]:
        """
        将DataFrame转换为BarData列表

        Args:
            df: 原始数据DataFrame
            symbol: VeighNa格式的合约代码
            exchange: 交易所
            interval: K线周期

        Returns:
            BarData列表
        """
        bars: list[BarData] = []
        adjustment: timedelta = INTERVAL_ADJUSTMENT_MAP[interval]

        for _ix, row in df.iterrows():
            dt: datetime = pd.to_datetime(row["datetime"]).to_pydatetime()

            # 数据源返回的是K线结束时间,回退到K线开始时间
            dt = dt - adjustment

            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=CHINA_TZ)

            bar: BarData = BarData(
                symbol=symbol,
                exchange=exchange,
                datetime=dt,
                interval=interval,
                volume=float(row.get("volume", 0) or 0),
                turnover=float(row.get("turnover", 0) or 0),
                open_interest=float(row.get("open_interest", 0) or 0),
                open_price=round_to(float(row.get("open", 0) or 0), 0.000001),
                high_price=round_to(float(row.get("high", 0) or 0), 0.000001),
                low_price=round_to(float(row.get("low", 0) or 0), 0.000001),
                close_price=round_to(float(row.get("close", 0) or 0), 0.000001),
                gateway_name="AK"
            )

            bars.append(bar)

        return bars
