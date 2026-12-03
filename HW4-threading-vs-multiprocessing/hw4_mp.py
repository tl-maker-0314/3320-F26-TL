import multiprocessing 
import queue

BUFFER_SIZE = 10
NUM_READERS = 3
NUM_PARSERS = 3

SENTINEL = None

def main():

    buffer = multiprocessing.Queue(maxsize=BUFFER_SIZE)

    filenames = input("Enter filenames separated by spaces, ie. file1.txt file2.txt file3.txt:\n").split()

    readers = []
    parsers = []

    for i in range(NUM_PARSERS):
        process = multiprocessing.Process(
            target=parser,
            args=(buffer, i + 1)
        )
        parsers.append(process)

    for i, filename in enumerate(filenames, start=1):
        process = multiprocessing.Process(
            target=reader,
            args=(buffer, filename, i)
        )
        readers.append(process)

    for process in parsers:
        process.start()

    for process in readers:
        process.start()

    for process in readers:
        process.join()

    for _ in range(NUM_PARSERS):
        buffer.put(SENTINEL)

    for process in parsers:
        process.join()

    print("All finished. No items left in buffer.")

    buffer.close()
    buffer.join_thread()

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

            print(f"Producer {producer_id} produced item {i}")



def parser(buffer, parser_id):

    while True:

        line = buffer.get()

        if line is SENTINEL:
            print(f"Consumer {parser_id} received stop signal - exiting.")
            break

        print(f"Consumer {parser_id} processed: {line.strip()}")

if __name__ == "__main__":
    main()