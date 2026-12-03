import threading 
import queue

BUFFER_SIZE = 10
NUM_READERS = 3
NUM_PARSERS = 3

SENTINEL = None

def main():

    buffer = queue.Queue(maxsize=BUFFER_SIZE)

    filenames = input("Enter filenames separated by spaces, ie. file1.txt file2.txt file3.txt:\n").split()

    readers = []
    parsers = []

    for i in range(NUM_PARSERS):
        thread = threading.Thread(
        target=parser,
        args=(buffer, i + 1))
        parsers.append(thread)

    for i, filename in enumerate(filenames, start=1):
        thread = threading.Thread(
        target=reader,
        args=(buffer, filename, i))
        readers.append(thread)

    for thread in parsers:
        thread.start()

    for thread in readers:
        thread.start()

    for thread in readers:
        thread.join()

    for _ in range(NUM_PARSERS):
        buffer.put(SENTINEL)

    buffer.join()

    for thread in parsers:
        thread.join()

    print("All finished. No items left in buffer.")

def reader(buffer, filename, producer_id):

    with open(filename, "r") as file:

        for i, line in enumerate(file):
            waiting = False

            while True:
                try:
                    buffer.put(line, timeout=0.1)
                    break

                except queue.Full:

                    if not waiting:
                        print(f"Producer {producer_id}: Buffer full - waiting...")
                        
                        waiting = True

            print(f"Producer {producer_id} produced item {i} | Buffer size: {buffer.qsize()}")



def parser(buffer, parser_id):

    while True:

        line = buffer.get()

        if line is SENTINEL:
            buffer.task_done()
            print(f"Consumer {parser_id} received stop signal - exiting.")
            break

        print(f"Consumer {parser_id} processed: {line.strip()}")

        buffer.task_done()

if __name__ == "__main__":
    main()