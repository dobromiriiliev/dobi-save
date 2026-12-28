# Dobi Save benchmarks

[Full v0.21.0 results](benchmark-v0.21.0.md) · [Measure your own workload](../README.md#measure-token-use-offline) · [Home](../README.md)

On 2,828 recorded commands, Dobi Save v0.21.0 with Dobi Token Lens reduced displayed text by **754,884 tokens (16.86%)** against an estimated baseline without either tool. The change from v0.20.0 saved **8,957 more tokens (0.24%)** on the same inputs, all from shorter labels.

## Compare releases on the same workload

| Workload | Comparison | Additional displayed tokens saved |
| --- | --- | ---: |
| [2,828 commands](benchmark-v0.21.0.md) | v0.21.0 vs v0.20.0 | 8,957 |
| [1,666 commands](benchmark-v0.20.0.md) | v0.20.0 vs v0.19.0 | 1,068 |
| [166 commands](benchmark-v0.18.0.md) | v0.18.0 vs v0.17.0 | 3,806 |

Each row compares two versions on the same sample. The samples differ across rows. Do not add their savings together. These estimates cover displayed text and exclude other chat traffic, local inference, caching and billing. The latest sample includes only three Claude Code shell commands.

## Automatic lookup

No recorded prompt qualified for file selection on the latest workload. The [separate file tests](benchmark-v0.21.0.md#automatic-file-lookup-checks) measure whether the selected lines contain the expected evidence. A shorter excerpt can still add overhead if the assistant reads the file again.
