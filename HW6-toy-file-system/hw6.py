BLOCK_SIZE = 256
BLOCKS_TOTAL = 256

INODES_TOTAL = 64
INODE_SIZE = 64
POINTERS_DIRECT = 10
POINTERS_INDIRECT = 64

DIRECTORY_ENTRY_SIZE = 32
FILENAME_SIZE_MAX = 28

BLOCK_SUPERBLOCK = 0
BLOCK_INODE_BITMAP = 1
BLOCK_DATA_BITMAP = 2

BLOCK_INODE_TABLE_START = 3
BLOCKS_INODE_TABLE = 16

BLOCK_DATA_START = 19
BLOCKS_DATA = 237

FILE_SIZE_MAX = 18944


#inode offsets for init
INODE_TYPE_OFFSET = 0
INODE_SIZE_OFFSET = 1
INODE_DIRECT_OFFSET = 5
INODE_INDIRECT_OFFSET = 45

class FSError(Exception):
    pass


class ToyFS:
    #either load existing or make new one
    def __init__(self, image_path=None):
        if image_path is not None:
            self.load(image_path)

            
        else:
            #creation
            self.disk = bytearray(BLOCK_SIZE * BLOCKS_TOTAL)


            # Superblock (store 0 when blank)
            self.disk[0:2] = BLOCK_SIZE.to_bytes(2, "little")
            self.disk[2:4] = BLOCKS_TOTAL.to_bytes(2, "little")
            self.disk[4:6] = INODES_TOTAL.to_bytes(2, "little")
            self.disk[6] = BLOCK_DATA_START

            #metadata reservation
            bitmap_offset = BLOCK_DATA_BITMAP * BLOCK_SIZE

            for block_num in range(BLOCK_DATA_START):
                byte_index = bitmap_offset + block_num // 8
                bit_index = block_num % 8

                self.disk[byte_index] |= (1 << bit_index)   #occupy

            #root
            inode_bitmap_offset = BLOCK_INODE_BITMAP * BLOCK_SIZE

            self.disk[inode_bitmap_offset] |= 1

            self.disk[bitmap_offset + BLOCK_DATA_START // 8] |= (1 << (BLOCK_DATA_START % 8))

            self.disk[BLOCK_INODE_TABLE_START * BLOCK_SIZE + INODE_TYPE_OFFSET] = 1

            self.disk[BLOCK_INODE_TABLE_START * BLOCK_SIZE + INODE_SIZE_OFFSET:
                    BLOCK_INODE_TABLE_START * BLOCK_SIZE + INODE_DIRECT_OFFSET] = BLOCK_SIZE.to_bytes(4, "little")

            self.disk[BLOCK_INODE_TABLE_START * BLOCK_SIZE + INODE_DIRECT_OFFSET:
                    BLOCK_INODE_TABLE_START * BLOCK_SIZE + INODE_DIRECT_OFFSET + 4] = BLOCK_DATA_START.to_bytes(4, "little")


        #persistence
    def save(self, image_path):
        with open(image_path, "wb") as image_file:
            image_file.write(self.disk)

    def load(self, image_path):
        with open(image_path, "rb") as image_file:
            self.disk = bytearray(image_file.read())

        if len(self.disk) != BLOCK_SIZE * BLOCKS_TOTAL:
            raise FSError("Invalid disk image.")

        if int.from_bytes(self.disk[0:2], "little") != BLOCK_SIZE:
            raise FSError("Invalid block size.")

        if int.from_bytes(self.disk[2:4], "little") != BLOCKS_TOTAL:
            raise FSError("Invalid block count.")

        if int.from_bytes(self.disk[4:6], "little") != INODES_TOTAL:
            raise FSError("Invalid inode count.")

    def find_inode(self, path):         #helper for all other functions

            if not isinstance(path, str) or not path.startswith("/"):
                raise FSError("Invalid path.")

            if path.endswith("/") and path != "/":
                raise FSError("Invalid path.")

            if "//" in path:
                raise FSError("Invalid path.")

            #root
            if path == "/":
                return 0

            #prase into components
            path_parts = path[1:].split("/")

            inode_num = 0

            for component in path_parts:

                inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_num * INODE_SIZE

                #make sure current inode is a directory
                if self.disk[inode_offset + INODE_TYPE_OFFSET] != 1:
                    raise FSError("Path component is not a directory.")

                block_dir = int.from_bytes(
                    self.disk[inode_offset + INODE_DIRECT_OFFSET:
                            inode_offset + INODE_DIRECT_OFFSET + 4],
                    "little"
                )

                block_offset = block_dir * BLOCK_SIZE

                #look through directories

                inode_found = False

                for i in range(BLOCK_SIZE // DIRECTORY_ENTRY_SIZE):

                    entry_offset = block_offset + i * DIRECTORY_ENTRY_SIZE

                    entry_name = self.disk[
                        entry_offset:entry_offset + FILENAME_SIZE_MAX
                    ].split(b"\x00", 1)[0]

                    if entry_name == b"":
                        continue



                    if entry_name == component.encode("utf-8"):

                        #read inode number
                        inode_num = int.from_bytes(
                            self.disk[entry_offset + FILENAME_SIZE_MAX:
                                    entry_offset + DIRECTORY_ENTRY_SIZE],
                            "little"
                        )

                        inode_found = True
                        break

                if not inode_found:
                    raise FSError("Path not found.")

            return inode_num


    def mkdir(self, path):
        if not isinstance(path, str) or not path.startswith("/"):
            raise FSError("Invalid path.")

        if path == "/":
            raise FSError("Directory already exists.")

        if path.endswith("/") or "//" in path:
            raise FSError("Invalid path.")

        #attempt to find parent if it exists
        parent_path, directory_name = path.rsplit("/", 1)

        if parent_path == "":
            parent_path = "/"

        directory_name_bytes = directory_name.encode("utf-8")

        if len(directory_name_bytes) > FILENAME_SIZE_MAX:
            raise FSError("Filename exceeds length limit.")

        inode_parent = self.find_inode(parent_path)

        inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_parent * INODE_SIZE

        inode_type = self.disk[inode_offset + INODE_TYPE_OFFSET]
        if inode_type != 1:
            raise FSError("Parent is not a valid directory.")


        #precheck
        block_parent = int.from_bytes(
            self.disk[inode_offset + INODE_DIRECT_OFFSET:
                    inode_offset + INODE_DIRECT_OFFSET + 4], "little")

        #stores the byte offset of the first empty directory entry in the parent's, should run everytime mkdr is called 
        entry_empty = None                  #directory entry pull

        for entry in range(BLOCK_SIZE // DIRECTORY_ENTRY_SIZE):

            entry_offset = block_parent * BLOCK_SIZE + entry * DIRECTORY_ENTRY_SIZE

            entry_name = self.disk[
                entry_offset:entry_offset + FILENAME_SIZE_MAX
            ].rstrip(b"\x00")

            
            if entry_name == directory_name_bytes:
                raise FSError("Directory already exists.")

            #remember first available entry
            if entry_name == b"" and entry_empty is None:
                entry_empty = entry_offset

        if entry_empty is None:
            raise FSError("Parent directory is full.")

        

        inode_bitmap_offset = BLOCK_INODE_BITMAP * BLOCK_SIZE

        inode_free = None

        for inode_num in range(INODES_TOTAL):


            byte_index = inode_bitmap_offset + inode_num // 8
            bit_index = inode_num % 8


            if not (self.disk[byte_index] &(1 << bit_index)):
                inode_free = inode_num
                break

        if inode_free is None:
            raise FSError("No free inodes.")


        bitmap_offset = BLOCK_DATA_BITMAP * BLOCK_SIZE

        block_free = None

        for block_num in range(BLOCK_DATA_START, BLOCKS_TOTAL):


            byte_index = bitmap_offset + block_num // 8
            bit_index = block_num % 8


            if not (self.disk[byte_index] & (1 << bit_index)):
                block_free = block_num
                break

        if block_free is None:
            raise FSError("No free data blocks.")


        #check inode occupation; if occupied, mark it
        byte_index = inode_bitmap_offset + inode_free // 8
        bit_index = inode_free % 8
        self.disk[byte_index] |= (1 << bit_index)

        byte_index = bitmap_offset + block_free // 8
        bit_index = block_free % 8
        self.disk[byte_index] |= (1 << bit_index)


        inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_free * INODE_SIZE
        self.disk[inode_offset:inode_offset + INODE_SIZE] = bytes(INODE_SIZE)

        self.disk[inode_offset + INODE_TYPE_OFFSET] = 1

        self.disk[inode_offset + INODE_SIZE_OFFSET:
                inode_offset + INODE_DIRECT_OFFSET] = BLOCK_SIZE.to_bytes(4, "little")

        self.disk[inode_offset + INODE_DIRECT_OFFSET:
                inode_offset + INODE_DIRECT_OFFSET + 4] = block_free.to_bytes(4, "little")


        block_offset = block_free * BLOCK_SIZE

        self.disk[block_offset:block_offset + BLOCK_SIZE] = bytes(BLOCK_SIZE)

        # add entry to parent
        self.disk[entry_empty:entry_empty + FILENAME_SIZE_MAX] = directory_name_bytes.ljust(FILENAME_SIZE_MAX, b"\x00")

        self.disk[entry_empty + FILENAME_SIZE_MAX:
                entry_empty + DIRECTORY_ENTRY_SIZE] = inode_free.to_bytes(4, "little")
    def write(self, path, data):

            if not isinstance(path, str) or not path.startswith("/"):
                raise FSError("Invalid path.")

            if path == "/":
                raise FSError("Invalid file path.")

            if path.endswith("/") or "//" in path:
                raise FSError("Invalid path.")

            if not isinstance(data, bytes):
                raise FSError("Data must be in bytes.")

            if len(data) > FILE_SIZE_MAX:
                raise FSError("File exceeds maximum size.")


            #precheck for file dupe find
            parent_path, file_name = path.rsplit("/", 1)

            if parent_path == "":
                parent_path = "/"

            file_name_bytes = file_name.encode("utf-8")
            if len(file_name_bytes) > FILENAME_SIZE_MAX:
                raise FSError("Filename exceeds length limit.")

            inode_parent = self.find_inode(parent_path)
            inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_parent * INODE_SIZE

            inode_type = self.disk[inode_offset + INODE_TYPE_OFFSET]

            if inode_type != 1:
                raise FSError("Parent is not a directory.")

            block_parent = int.from_bytes(
                self.disk[inode_offset + INODE_DIRECT_OFFSET:
                        inode_offset + INODE_DIRECT_OFFSET + 4], "little")

            entry_empty = None

            for entry in range(BLOCK_SIZE // DIRECTORY_ENTRY_SIZE):

                entry_offset = block_parent*BLOCK_SIZE + entry*DIRECTORY_ENTRY_SIZE

                entry_name = self.disk[entry_offset:entry_offset + FILENAME_SIZE_MAX].rstrip(b"\x00")

                if entry_name == file_name_bytes:
                    raise FSError("File already exists.")

                if entry_name == b"" and entry_empty is None:
                    entry_empty = entry_offset

            if entry_empty is None:
                raise FSError("Parent directory is full.")


            inode_bitmap_offset = BLOCK_INODE_BITMAP * BLOCK_SIZE
            inode_free = None

            for inode_num in range(INODES_TOTAL):
                byte_index = inode_bitmap_offset + inode_num // 8
                bit_index = inode_num % 8

                if not (self.disk[byte_index] & (1 << bit_index)):
                    inode_free = inode_num
                    break

            if inode_free is None:
                raise FSError("No free inodes.")

            #one indirect if over 10
            blocks_needed = (len(data) + BLOCK_SIZE - 1) // BLOCK_SIZE
            indirect_needed = 1 if blocks_needed > POINTERS_DIRECT else 0
            blocks_total_needed = blocks_needed + indirect_needed


            bitmap_offset = BLOCK_DATA_BITMAP * BLOCK_SIZE
            blocks_free = []

            if blocks_total_needed > 0:

                for block_num in range(BLOCK_DATA_START, BLOCKS_TOTAL):
                    byte_index = bitmap_offset + block_num // 8
                    bit_index = block_num % 8

                    if not (self.disk[byte_index] & (1 << bit_index)):
                        blocks_free.append(block_num)

                        if len(blocks_free) == blocks_total_needed:
                            break

            if len(blocks_free) < blocks_total_needed:
                raise FSError("Inadequate free data blocks.")

            data_blocks = blocks_free[:blocks_needed]

            indirect_block = None
            if indirect_needed:
                indirect_block = blocks_free[-1]

            #storing bytes instead of 0s
            for i in range(blocks_needed):

                block_offset = blocks_free[i] * BLOCK_SIZE

                data_start = i * BLOCK_SIZE
                data_end = data_start + BLOCK_SIZE

                self.disk[block_offset:block_offset + BLOCK_SIZE] = data[data_start:data_end].ljust(BLOCK_SIZE, b"\x00")

            inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_free * INODE_SIZE

            self.disk[inode_offset:inode_offset + INODE_SIZE] = bytes(INODE_SIZE)

            self.disk[inode_offset + INODE_TYPE_OFFSET] = 2

            self.disk[inode_offset + INODE_SIZE_OFFSET:
                    inode_offset + INODE_DIRECT_OFFSET] = len(data).to_bytes(4, "little")

            #direct pointers
            for i in range(min(blocks_needed, POINTERS_DIRECT)):

                pointer_offset = inode_offset + INODE_DIRECT_OFFSET + i * 4

                self.disk[pointer_offset:pointer_offset + 4] = blocks_free[i].to_bytes(4, "little")

            # indirect pointers
            if indirect_block is not None:

                block_offset = indirect_block * BLOCK_SIZE

                for i in range(blocks_needed - POINTERS_DIRECT):

                    pointer_offset = block_offset + i * 4

                    self.disk[pointer_offset:pointer_offset + 4] = data_blocks[POINTERS_DIRECT + i].to_bytes(4, "little")
            #store
            if indirect_block is not None:

                pointer_offset = inode_offset + INODE_INDIRECT_OFFSET

                self.disk[pointer_offset:pointer_offset + 4] = indirect_block.to_bytes(4, "little")

            byte_index = inode_bitmap_offset + inode_free // 8
            bit_index = inode_free % 8

            self.disk[byte_index] |= (1 << bit_index)

            #flag as occupied
            for block_num in blocks_free:

                byte_index = bitmap_offset + block_num // 8
                bit_index = block_num % 8

                self.disk[byte_index] |= (1 << bit_index)

            self.disk[entry_empty:entry_empty + FILENAME_SIZE_MAX] = file_name_bytes.ljust(FILENAME_SIZE_MAX, b"\x00")                  #ljust - python doc says left adjusted and padded to wanted width

            self.disk[entry_empty + FILENAME_SIZE_MAX:
                    entry_empty + DIRECTORY_ENTRY_SIZE] = inode_free.to_bytes(4, "little")



    def read(self, path):

        if not isinstance(path, str) or not path.startswith("/"):
            raise FSError("Invalid path.")

        if path == "/" or path.endswith("/") or "//" in path:
            raise FSError("Invalid file path.")

        parent_path, file_name = path.rsplit("/", 1)

        if parent_path == "":
            parent_path = "/"

        inode_file = self.find_inode(path)
        inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_file * INODE_SIZE

        inode_type = self.disk[inode_offset + INODE_TYPE_OFFSET]

        if inode_type != 2:
            raise FSError("Not a regular file.")

        file_size = int.from_bytes(
            self.disk[inode_offset + INODE_SIZE_OFFSET:
                    inode_offset + INODE_DIRECT_OFFSET], "little"
        )

        blocks_needed = (file_size + BLOCK_SIZE - 1) // BLOCK_SIZE

        data = bytearray()

        #direct pointers
        for i in range(min(blocks_needed, POINTERS_DIRECT)):

            pointer_offset = inode_offset + INODE_DIRECT_OFFSET + i * 4

            block_num = int.from_bytes(self.disk[pointer_offset:pointer_offset + 4], "little")

            block_offset = block_num * BLOCK_SIZE

            data.extend(self.disk[block_offset:block_offset + BLOCK_SIZE])

        #indirect pointers
        if blocks_needed > POINTERS_DIRECT:

            pointer_offset = inode_offset + INODE_INDIRECT_OFFSET

            indirect_block = int.from_bytes(
                self.disk[pointer_offset:pointer_offset + 4], "little"
            )

            for i in range(blocks_needed - POINTERS_DIRECT):

                pointer_offset = indirect_block * BLOCK_SIZE + i * 4

                block_num = int.from_bytes(
                    self.disk[pointer_offset:pointer_offset + 4], "little"
                )

                block_offset = block_num * BLOCK_SIZE

                data.extend(self.disk[block_offset:block_offset + BLOCK_SIZE])

        return bytes(data[:file_size])

    def cat(self, path):
        data = self.read(path)
        return data.decode("utf-8")


    def ls(self, path):

        if not isinstance(path, str) or not path.startswith("/"):                                   #validation reuse
            raise FSError("Invalid path.")

        if path.endswith("/") and path != "/":
            raise FSError("Invalid path.")

        if "//" in path:
            raise FSError("Invalid path.")

        inode_dir = self.find_inode(path)
        inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_dir * INODE_SIZE

        inode_type = self.disk[inode_offset + INODE_TYPE_OFFSET]

        if inode_type != 1:
            raise FSError("Not a valid directory.")

        block_dir = int.from_bytes(
            self.disk[inode_offset + INODE_DIRECT_OFFSET:
                    inode_offset + INODE_DIRECT_OFFSET + 4], "little"
        )


        #prep list and scroll through direcotry entries

        entries = []
        for entry in range(BLOCK_SIZE // DIRECTORY_ENTRY_SIZE):

            entry_offset = block_dir * BLOCK_SIZE + entry * DIRECTORY_ENTRY_SIZE

            entry_name = self.disk[
                entry_offset:entry_offset + FILENAME_SIZE_MAX
            ].rstrip(b"\x00")

            if entry_name == b"":
                continue
        
            inode_num = int.from_bytes(
                self.disk[
                    entry_offset + FILENAME_SIZE_MAX:
                    entry_offset + DIRECTORY_ENTRY_SIZE
                ], "little"
            )

            inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_num * INODE_SIZE

            file_size = int.from_bytes(
                self.disk[
                    
                    inode_offset + INODE_SIZE_OFFSET:
                    
                    inode_offset + INODE_DIRECT_OFFSET

                ], "little"
    )
            
            inode_type = self.disk[inode_offset + INODE_TYPE_OFFSET]
            if inode_type == 1:
                entry_name += b"/"

            entries.append((entry_name.decode("utf-8"), file_size))
       
        return entries


    def stat(self, path):

        if not isinstance(path, str) or not path.startswith("/"):
            raise FSError("Invalid path.")

        if path.endswith("/") and path != "/":
            raise FSError("Invalid path.")

        if "//" in path:
            raise FSError("Invalid path.")

        inode_num = self.find_inode(path)
        inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_num * INODE_SIZE
        inode_file_offset = inode_offset


        inode_type = self.disk[inode_offset + INODE_TYPE_OFFSET]

        #retrivals 
        
        #inode

        file_size = int.from_bytes(
            self.disk[

                inode_offset + INODE_SIZE_OFFSET:
                inode_offset + INODE_DIRECT_OFFSET

            ], "little"
        )

        if inode_type == 1:
            file_type = "directory"

        elif inode_type == 2:
            file_type = "file"
        else:

            raise FSError("Invalid inode type.")

        #blocks direct
        
        blocks_needed = (file_size + BLOCK_SIZE - 1) // BLOCK_SIZE

        blocks = []


        for i in range(min(blocks_needed, POINTERS_DIRECT)):

            pointer_offset = inode_offset + INODE_DIRECT_OFFSET + i * 4

            block_num = int.from_bytes(
                self.disk[pointer_offset:pointer_offset + 4], "little"
            )

            blocks.append(block_num) 

        #blocks indirect
        if blocks_needed > POINTERS_DIRECT:

            pointer_offset = inode_offset + INODE_INDIRECT_OFFSET

            indirect_block = int.from_bytes(
                self.disk[pointer_offset:pointer_offset + 4], "little"
            )

            for i in range(blocks_needed - POINTERS_DIRECT):

                pointer_offset = indirect_block * BLOCK_SIZE + i * 4

                block_num = int.from_bytes(
                    self.disk[pointer_offset:pointer_offset + 4], "little"
                )

                blocks.append(block_num)

            blocks.append(indirect_block)

        info = {

            "type": file_type,
            "inode": inode_num,
            "size": file_size,
            "blocks": blocks
        }

        return info

    def fsstat(self):

        #inode bitmap
        inode_offset = BLOCK_INODE_BITMAP * BLOCK_SIZE

        inodes_used = 0

        for i in range(INODES_TOTAL):

            byte_index = i // 8
            bit_index = i % 8

            if self.disk[inode_offset + byte_index] & (1 << bit_index):
                inodes_used += 1

        #data bitmap
        block_offset = BLOCK_DATA_BITMAP * BLOCK_SIZE

        blocks_used = 0

        for i in range(BLOCK_DATA_START, BLOCKS_TOTAL):

            byte_index = i // 8
            bit_index = i % 8

            if self.disk[block_offset + byte_index] & (1 << bit_index):
                blocks_used += 1



        inodes_free = INODES_TOTAL - inodes_used
        blocks_free = BLOCKS_DATA - blocks_used

        info = {
            "blocks_total": BLOCKS_DATA,
            "blocks_used": blocks_used,
            "blocks_free": blocks_free,
            "inodes_total": INODES_TOTAL,
            "inodes_used": inodes_used,
            "inodes_free": inodes_free
        }

        return info

    def rm(self, path):

        if not isinstance(path, str) or not path.startswith("/"):
            raise FSError("Invalid path.")

        if path == "/" or path.endswith("/") or "//" in path:
            raise FSError("Invalid path.")

        parent_path, file_name = path.rsplit("/", 1)

        if parent_path == "":
            parent_path = "/"

        inode_num = self.find_inode(path)
        inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_num * INODE_SIZE
        inode_file_offset = inode_offset

        inode_type = self.disk[inode_offset + INODE_TYPE_OFFSET]

        if inode_type != 1 and inode_type != 2:
            raise FSError("Invalid inode type.")

        #check empty or not
        if inode_type == 1:

            block_dir = int.from_bytes(
                self.disk[
                    inode_offset + INODE_DIRECT_OFFSET:
                    inode_offset + INODE_DIRECT_OFFSET + 4
                ], "little"
            )

            for entry in range(BLOCK_SIZE // DIRECTORY_ENTRY_SIZE):

                entry_offset = block_dir * BLOCK_SIZE + entry * DIRECTORY_ENTRY_SIZE

                entry_name = self.disk[
                    entry_offset:entry_offset + FILENAME_SIZE_MAX
                ].rstrip(b"\x00")

                if entry_name != b"":
                    raise FSError("Directory is not empty.")

        #calculate inode usage
        file_size = int.from_bytes(
            self.disk[
                inode_offset + INODE_SIZE_OFFSET:
                inode_offset + INODE_DIRECT_OFFSET
            ], "little"
        )

        blocks_needed = (file_size + BLOCK_SIZE - 1) // BLOCK_SIZE

        blocks = []

        #direct pointers
        for i in range(min(blocks_needed, POINTERS_DIRECT)):

            pointer_offset = inode_offset + INODE_DIRECT_OFFSET + i * 4

            block_num = int.from_bytes(
                self.disk[pointer_offset:pointer_offset + 4], "little"
            )

            blocks.append(block_num)

        block_indirect = None

        if blocks_needed > POINTERS_DIRECT:

            pointer_offset = inode_offset + INODE_INDIRECT_OFFSET

            block_indirect = int.from_bytes(
                self.disk[pointer_offset:pointer_offset + 4], "little"
            )

            for i in range(blocks_needed - POINTERS_DIRECT):

                pointer_offset = block_indirect * BLOCK_SIZE + i * 4

                block_num = int.from_bytes(
                    self.disk[pointer_offset:pointer_offset + 4], "little"
                )

                blocks.append(block_num)

        #discover the parent directory
        inode_parent = self.find_inode(parent_path)

        inode_offset = BLOCK_INODE_TABLE_START * BLOCK_SIZE + inode_parent * INODE_SIZE

        if self.disk[inode_offset + INODE_TYPE_OFFSET] != 1:
            raise FSError("Parent is not a directory.")

        block_parent = int.from_bytes(
            self.disk[
                inode_offset + INODE_DIRECT_OFFSET:
                inode_offset + INODE_DIRECT_OFFSET + 4
            ], "little"
        )

        #find directory entry
        file_name_bytes = file_name.encode("utf-8")

        entry_found = False

        for entry in range(BLOCK_SIZE // DIRECTORY_ENTRY_SIZE):

            entry_offset = block_parent * BLOCK_SIZE + entry * DIRECTORY_ENTRY_SIZE

            entry_name = self.disk[
                entry_offset:entry_offset + FILENAME_SIZE_MAX
            ].rstrip(b"\x00")

            if entry_name == file_name_bytes:
                entry_found = True
                break

        if not entry_found:
            raise FSError("Directory entry not found.")

        #freetheblocks
        block_offset = BLOCK_DATA_BITMAP * BLOCK_SIZE

        for block_num in blocks:

            byte_index = block_num // 8
            bit_index = block_num % 8

           
            self.disk[block_offset + byte_index] &= ~(1 << bit_index)

        if block_indirect is not None:

            byte_index = block_indirect // 8
            bit_index = block_indirect % 8

            self.disk[block_offset + byte_index] &= ~(1 << bit_index)

        #free inode
        inode_bitmap_offset = BLOCK_INODE_BITMAP * BLOCK_SIZE

        byte_index = inode_num // 8
        bit_index = inode_num % 8

        self.disk[inode_bitmap_offset + byte_index] &= ~(1 << bit_index)

        #clear inode contents
        self.disk[
            inode_file_offset:inode_file_offset + INODE_SIZE
        ] = b"\x00" * INODE_SIZE

        # remove parent directory entry
        self.disk[
            entry_offset:entry_offset + DIRECTORY_ENTRY_SIZE
        ] = b"\x00" * DIRECTORY_ENTRY_SIZE

    def main():

        fs = ToyFS()

        print("Toy filesystem initialized.")
        print(fs.fsstat())


    if __name__ == "__main__":
        main()