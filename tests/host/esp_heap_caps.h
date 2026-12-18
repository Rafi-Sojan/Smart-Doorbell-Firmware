#pragma once
// Host-only shim for compiling the portable C inference path in tests.
#include <cstdlib>
#include <cstddef>
#include <cstdint>
constexpr uint32_t MALLOC_CAP_INTERNAL = 1, MALLOC_CAP_8BIT = 2, MALLOC_CAP_SPIRAM = 4;
inline void heap_caps_free(void *p) { std::free(p); }
inline void *heap_caps_aligned_alloc(size_t, size_t n, uint32_t) { return std::malloc(n); }
inline size_t heap_caps_get_largest_free_block(uint32_t) { return 0; }
