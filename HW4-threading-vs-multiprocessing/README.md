Comparison: threading threads were replaced by multiprocessing processes, and since multiprocessing does not support task tracking, so any queue tasking tracking method was removed. In threading, the GIL limited my performance as it only allows one thread at a time. By using multithreading, each process gets its own GIL.

