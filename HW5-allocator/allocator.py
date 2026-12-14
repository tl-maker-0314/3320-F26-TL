def main():
    pool_input = input("Enter pool size: ").strip()

    if pool_input:
        try:
            pool_size = int(pool_input)
        except ValueError:
            pool_size = 1000

    else:
        pool_size = 1000
    allocator = MemoryAllocator(pool_size)


    print(" Simulated Memory Allocator")
    print("Commands: alloc, free, stats, map, policy, exit")

    while True:
        try:
            command = input("alloc> ").strip().split()

            if not command:
                continue

            if not process_command(command, allocator):
                break

        except (EOFError, KeyboardInterrupt):
            print()
            break


class Bloc:
    def __init__(self, start, size, name=None):
        self.start = start
        self.size = size
        self.name = name

    def is_free(self):
        return self.name is None

class MemoryAllocator:

    def __init__(self, pool_size=1000, policy="first"):
        if not isinstance(pool_size, int) or pool_size <= 0:
            raise ValueError("Pool size must be a positive integer.")

        self.pool_size = pool_size
        self.policy = policy
        self.blocs = [Bloc(0, pool_size)]



    def find_holes(self):
        return [bloc for bloc in self.blocs if bloc.is_free()]

    def get_size(self, bloc):
        return bloc.size

    def find_hole(self, size):
        #to find suitable hole
        candidates = [
            bloc for bloc in self.find_holes()
            if bloc.size >= size
        ]

        if not candidates:
            return None

        if self.policy == "first":
            return candidates[0]

        if self.policy == "best":
            return min(candidates, key=self.get_size)

        if self.policy == "worst":
            return max(candidates, key=self.get_size)



    def allocate(self, name, size):
        name = name.upper()

        if not name:
            print("Error: Allocation name cannot be empty.")
            return

        if not isinstance(size, int) or size <= 0:
            print("Error: Size must be a positive integer.")
            return

        #prevent dupes
        if any(
            bloc.name == name for bloc in self.blocs
        ):
            print(f"Error: {name} is already allocated.")
            return

        hole = self.find_hole(size)

        if hole is None:
            print(f"Error: Not enough memory for {name}.")
            return


        start = hole.start
        original_size = hole.size

        index = self.blocs.index(hole)

        self.blocs[index] = Bloc(start, size, name)

        remaining = original_size - size

        if remaining > 0:
            new_hole = Bloc(start + size, remaining)
            self.blocs.insert(index+1, new_hole)

        print(f"{name}: {size} bytes at [{start}-{start + size})")




    def free(self, name):
        name = name.upper()

        for bloc in self.blocs:
            if bloc.name == name:
                start = bloc.start
                size = bloc.size

                bloc.name = None

                self.coalesce()

                print(
                    f"{name} freed "
                    f"(hole [{start}-{start + size}) {size} bytes)"
                )
                return

        print(f"Error: Allocation '{name}' not found.")


    def coalesce(self):
        i = 0

        while i < len(self.blocs) - 1:
            current = self.blocs[i]
            next_bloc = self.blocs[i + 1]

            #merge!
            if current.is_free() and next_bloc.is_free():

                current.size += next_bloc.size



                self.blocs.pop(i + 1)

            else:
                i += 1

    def set_policy(self, policy):
        policy = policy.lower()

        valid_policies = ("first", "best", "worst")

        aliases = {
            "first-fit": "first",
            "best-fit": "best",
            "worst-fit": "worst"
        }

        policy = aliases.get(policy, policy)

        if policy not in valid_policies:
            print("Error: Please select first, best, or worst.")
            return False

        self.policy = policy

        policy_name = {
            "first": "first-fit",
            "best": "best-fit",
            "worst": "worst-fit"
        }

        print(f"policy: {policy_name[self.policy]}")
        return True

    def get_used_memory(self):
        return sum(
            bloc.size for bloc in self.blocs
            if not bloc.is_free()
        )

    def get_free_memory(self):
        return sum(
            bloc.size for bloc in self.blocs
            if bloc.is_free()
        )

    def get_largest_hole(self):
        holes = self.find_holes()

        if not holes:
            return 0

        return max(bloc.size for bloc in holes)

    def get_fragmentation(self):
        free = self.get_free_memory()

        if free == 0:
            return 0

        largest = self.get_largest_hole()

        return (1 - largest / free) * 100

    def get_internal_waste(self):
        return 0


    def stats(self):
        used = self.get_used_memory()
        free = self.get_free_memory()
        holes = self.find_holes()
        largest = self.get_largest_hole()
        fragmentation = self.get_fragmentation()
        waste = self.get_internal_waste()

        print(
            f"Pool: {self.pool_size} bytes | "
            f"Used: {used} bytes | "
            f"Free: {free} bytes | "
            f"Holes: {len(holes)}"
)

        print(
            f"Largest hole: {largest} bytes | "
            f"Fragmentation: {fragmentation:.1f}%"
        )

        print(f"internal waste {waste} bytes")

        free_list = " ".join(
            f"[{bloc.start}-{bloc.start + bloc.size})"
            for bloc in holes
        )

        print(f"free list: {free_list}")


    def map(self):
        print("Memory map:")

        for bloc in self.blocs:
            end = bloc.start + bloc.size

            if bloc.is_free():
                print(
                    f"[{bloc.start}-{end}) "
                    f"{bloc.size} bytes FREE"
                )
            else:
                print(
                    f"[{bloc.start}-{end}) "
                    f"{bloc.size} bytes {bloc.name}"
                )


def process_command(command, allocator):

    action = command[0].lower()

    if action == "alloc":
        if len(command) != 3:
            print("Usage: alloc <name> <size>")
            return True

        name = command[1]

        try:
            size = int(command[2])
        except ValueError:
            print("Error: Size must be an integer.")
            return True

        allocator.allocate(name, size)

    elif action == "free":
        if len(command) != 2:
            print("Usage: free <name>")
            return True

        allocator.free(command[1])

    elif action == "stats":
        if len(command) != 1:
            print("Usage: stats")
            return True

        allocator.stats()

    elif action == "map":
        if len(command) != 1:
            print("Usage: map")
            return True

        allocator.map()

    elif action == "policy":
        if len(command) != 2:
            print("Usage: policy <first|best|worst>")
            return True

        allocator.set_policy(command[1])

    elif action == "exit":
        if len(command) != 1:
            print("Usage: exit")
            return True

        return False

    else:
        print(f"Unknown command: {action}")

    return True

if __name__ == "__main__":
    main()