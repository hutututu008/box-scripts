# -*- coding: utf-8 -*-
"""15分钟MA均线策略回测: 513180 恒生科技 / 518880 黄金
策略: 收盘价上穿MA(N)买入, 下穿MA(N)卖出(全仓进出)
成本: 单边 0.015% (佣金+滑点近似)
"""
import sys, itertools, json
import pandas as pd
import akshare as ak

COST = 0.00015  # 单边成本
import os
CACHE = "/data/projects/quant/data"
def fetch(sym, days=120):
    os.makedirs(CACHE, exist_ok=True)
    cf = f"{CACHE}/{sym}_15m.csv"
    if os.path.exists(cf):
        df = pd.read_csv(cf, parse_dates=['dt'])
        if len(df) > 100:
            return df
    df = ak.fund_etf_hist_min_em(symbol=sym, period="15", adjust="")
    df.columns = [c if isinstance(c,str) else c for c in df.columns]
    # akshare 中文列: 时间/开盘/收盘/最高/最低/成交量...
    time_col = [c for c in df.columns if '时间' in str(c)][0]
    close_col = [c for c in df.columns if c=='收盘' or '收盘' in str(c)][0]
    df[time_col] = pd.to_datetime(df[time_col])
    df = df.sort_values(time_col).reset_index(drop=True)
    df = df.rename(columns={time_col:'dt', close_col:'close'})
    df = df[['dt','close']]
    df.to_csv(cf, index=False)
    return df

def backtest(df, n):
    ma = df['close'].rolling(n).mean()
    pos = (df['close'] > ma).astype(int)
    sig = pos.diff().fillna(0)
    ret = df['close'].pct_change().fillna(0)
    # 持仓收益: 当期持仓 * 当期收益 - 交易成本
    fee = sig.abs() * COST
    strat = (pos.shift(1).fillna(0) * ret) - fee
    equity = (1 + strat).cumprod()
    total = equity.iloc[-1] - 1
    trades = int((sig != 0).sum())
    wins = 0
    # 统计每次开仓到平仓的盈亏
    in_pos = False; entry_eq = 1.0; pnls = []
    for i in range(len(df)):
        if sig.iloc[i] == 1 and not in_pos:
            in_pos = True; entry_eq = equity.iloc[i] if i>0 else 1.0
        elif sig.iloc[i] == -1 and in_pos:
            in_pos = False; pnls.append(equity.iloc[i]/entry_eq - 1)
    if in_pos and pnls or (in_pos and equity.iloc[-1] != entry_eq):
        pnls.append(equity.iloc[-1]/entry_eq - 1)
    if pnls: wins = sum(1 for p in pnls if p > 0)
    dd = (equity/equity.cummax() - 1).min()
    return dict(n=n, total=round(total*100,2), trades=trades,
                wins=wins, winrate=round(wins/len(pnls)*100,1) if pnls else 0,
                maxdd=round(dd*100,2))

def run(sym, name):
    print(f"\n===== {name} ({sym}) 15分钟MA网格 =====")
    df = fetch(sym)
    print(f"数据: {len(df)} 根K线  {df['dt'].iloc[0]} ~ {df['dt'].iloc[-1]}")
    rows = []
    for n in [5,10,15,20,25,30,40,50,60]:
        r = backtest(df, n); rows.append(r)
        print(f"MA{n:>3}: 总收益{r['total']:>8.2f}%  交易{r['trades']:>4}次  "
              f"胜率{r['winrate']:>5.1f}%  最大回撤{r['maxdd']:>7.2f}%")
    best = max(rows, key=lambda r: r['total'])
    print(f"\n>>> {name} 最优: MA{best['n']}  总收益{best['total']}%  "
          f"{best['trades']}次  胜率{best['winrate']}%  回撤{best['maxdd']}%")
    pd.DataFrame(rows).to_csv(f"/data/projects/quant/results/{sym}_ma_grid.csv", index=False)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else sys.argv[1])
    else:
        run("513180", "恒生科技ETF")
        run("518880", "黄金ETF")
