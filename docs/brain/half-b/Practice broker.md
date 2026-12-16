# Practice broker

Owner: Half B
Source files: src/gems/practice_broker.py
Last checked: 2026-12-16

A pretend broker. It never connects to anything. [code]
- Orders: buy or sell; kinds limit, stop, market; statuses open, filled, cancelled, rejected. An accepted order is not filled until a price reaches it. [code]
- A repeat of the same client id never makes a second order. [code]
- A sell larger than what is held (less what is already promised to other sells) is rejected: no short selling. [code]
- It can lose requests or replies on purpose, can part-fill, and can be disconnected, so [Execution](Execution.md) can be tested against failures. [code]
- No charges or slippage. Its money results are not real performance. [code] [docs]
- It is not saved. A restart of the program does not restart it. [docs]
