# Firmware Profile Format

The exported binary file is:

`generated/exports/firmware_exports/parent_runtime_profile_package.bin`

Binary header format:

```c
// Little-endian
// magic = "STMPROF1"
struct profile_package_header {
    char magic[8];
    uint32_t schema_version;
    uint32_t payload_length;
    uint32_t payload_crc32;
    uint32_t profile_count;
};
```

The payload is deterministic JSON encoded as UTF-8. The parent firmware should:

1. Read the header.
2. Check the magic.
3. Check the schema version.
4. Read the payload.
5. Verify CRC32.
6. Reject the package if the active card ID is not listed.
7. Keep VTARGET off until a valid profile is selected.
