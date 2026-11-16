"""Mock Moomoo paper broker reproducing the shapes captured in docs/broker-shapes.md.

Partial fills follow the handbook rule: per step an order fills at most market volume x 20 shares.
"""
from __future__ import annotations


class MockBroker:
    def __init__(self, account_id="PRAC456", price=500.0, reject_symbols=(), order_list_unauthorized=False):
        self.account_id = str(account_id)
        self.price = {"SPY": price, "QQQ": price}
        self.orders = []
        self.positions = {}
        self.next_id = 3378500
        self.reject_symbols = set(reject_symbols)
        self.order_list_unauthorized = order_list_unauthorized
        self.calls = 0

    def input_order(self, acc_id, market, symbol, order_type, order_side, qty, text="", price=None, **_):
        self.calls += 1
        if str(acc_id) != self.account_id:
            return {"ret_code": -1, "ret_msg": "account not found", "data": None}
        if order_type not in (1, 3):
            raise ValueError("params/order_type must be equal to one of the allowed values")
        if len(text) > 100:
            raise ValueError("params/text must NOT have more than 100 characters")
        if symbol in self.reject_symbols:
            return {"ret_code": -1, "ret_msg": "order rejected: symbol not tradable", "data": None}
        self.next_id += 1
        oid = str(self.next_id)
        self.orders.insert(0, {"order_id": oid, "symbol": symbol, "stock_name": symbol, "market": 2,
                               "side": order_side, "order_type": order_type, "order_trade_time_type": 1,
                               "price": str(price if price is not None else self.price.get(symbol, 0) * 0.83),
                               "aux_price": None, "qty": str(qty), "cum_qty": "0", "avg_fill_price": "0",
                               "status": 2, "text": text, "time_in_force": 0,
                               "create_time": "1794852389000000", "update_time": "1794852389000000"})
        return {"ret_code": 0, "ret_msg": "success", "data": {"order_id": oid}}

    def cancel_order(self, acc_id, market, order_id):
        for o in self.orders:
            if o["order_id"] == str(order_id) and o["status"] in (2, 3):
                o["status"] = 5
                return {"ret_code": 0, "ret_msg": "success", "data": {"order_id": str(order_id)}}
        return {"ret_code": -1, "ret_msg": "order not cancellable", "data": None}

    def step(self, volume=10**9):
        """Fill working orders up to volume x 20 each."""
        for o in self.orders:
            if o["status"] not in (2, 3):
                continue
            remaining = int(o["qty"]) - int(o["cum_qty"])
            fill = min(remaining, int(volume) * 20)
            if fill <= 0:
                continue
            px = self.price.get(o["symbol"], 0.0)
            cum = int(o["cum_qty"]) + fill
            o["cum_qty"] = str(cum)
            o["avg_fill_price"] = str(px)
            o["status"] = 4 if cum == int(o["qty"]) else 3
            sign = 1 if o["side"] == 1 else -1
            self.positions[o["symbol"]] = self.positions.get(o["symbol"], 0) + sign * fill

    def history_order_list(self, acc_id, market, page_size=50, **_):
        if self.order_list_unauthorized:
            raise PermissionError("Unauthorized")
        return {"ret_code": 0, "ret_msg": "success", "data": {"orders": self.orders[:page_size]},
                "pagination": {"has_more": False, "next_key": ""}}

    def position_list(self, acc_id, market):
        rows = [{"symbol": s, "stock_name": s, "market": 100, "pstn_id": "1", "pstn_type": 1, "qty": str(q),
                 "qty_avbl": str(q), "buy_avg_price": str(self.price[s]), "cost_price": str(self.price[s]),
                 "cur_price": str(self.price[s]), "mv": str(q * self.price[s]), "profit": "0", "profit_ratio": "0",
                 "today_turnover": "0"} for s, q in self.positions.items()]
        return {"ret_code": 0, "ret_msg": "success", "data": {"positions": rows}}

    def send_outbox(self, ledger):
        for call in ledger.outbox():
            resp = self.input_order(**call["arguments"])
            ledger.record_submit(call["key"], resp)
