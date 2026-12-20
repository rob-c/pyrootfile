# pyrootfile

Pure-Python classic CERN ROOT binary file container, block compression codec, and `TStreamerInfo` schema toolkit—with NumPy as the only hard dependency (no CERN ROOT or XRootD required for local files).

## Features

- **Container & key reader (`pyrootfile.container`)**: Open 32-bit and 64-bit `.root` files via `pyrootfile.open_file(path)`, walk `TDirectory` trees, inspect `TKey` metadata, and read decompressed record payloads.
- **ROOT block compression (`pyrootfile.compression`)**: Pure-Python & accelerated framing for ZLIB, LZMA, LZ4, and ZSTD ROOT compression blocks (`compress`, `decompress`, `CODES`, `LEVELS`).
- **Big-endian ROOT stream cursor (`pyrootfile.buffer`)**: Versioned byte-count headers, object maps (`MAP_OFFSET`, `NEW_CLASS_TAG`), `TString`, `TObject`, `TDatime`, and vectorised array extraction (`gather`, `numbers`).
- **C++ typename & streamer-info engine (`pyrootfile.streamers`, `pyrootfile.cxx`, `pyrootfile.winfo`, `pyrootfile.wclasses`, `pyrootfile.wdeclared`)**: Read and reconcile a file's `TStreamerInfo` layouts, compute ROOT class checksums, and look up or synthesize ROOT 6.40 streamer schemas.

## Quick start

```python
import pyrootfile

with pyrootfile.open_file("data.root") as f:
    print(f.version, f.keys(), f.classnames())
    raw_bytes = f.raw(f.keys()[0])
    streamers = f.streamers()
```

## RNTuple fields and page options

Use `VariantSpec(np.int32, str)` from `pyrootfile.rntuple.writer` to declare a
variant. Write `(0, 42)`, `(1, "text")` or `None` for a valueless entry.
`field.array(tagged=True)` preserves the zero-based index at every nesting
level. The default read returns the selected values.

`CollectionSpec("std::optional<float>", np.float32)` and
`CollectionSpec("std::unique_ptr<float>", np.float32)` each accept a value
or `None`. Use `"std::byte"` for the native byte field.

`WritableRNTuple` accepts `merge_pages=True` to share identical encoded pages
within a cluster. This requires page checksums, enabled by default. With
`page_checksums=False`, pages omit their trailers. Use `allow_empty=True` to
count entries in a schema without fields.

For a record serialised by a class streamer, declare the field with
`pyrootfile.rntuple.writer.StreamerSpec(cxx, (version, checksum))`. Supply
one bytes object per entry and append the corresponding type information
to the writer's `extra_type_info` as `(0, 0, "", serialised_list)`.
The reader hands back the bytes with the shared metadata in `.infos`.
The host dictionary layer interprets the class members.

For a type such as `std::atomic<std::int32_t>` whose value lives in one
child field, use `WrapperSpec("std::atomic<std::int32_t>", np.int32)` from
`pyrootfile.rntuple.writer`. Pass ordinary integers when filling the field.
The outer leaf keeps the C++ type and the child stores the values. The
optional `member` and `stamp` arguments preserve the child name and the
version and checksum of a wrapped type.
