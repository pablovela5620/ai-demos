"""Decode a raw HEVC stream without a container, and check it against the MP4 decode.

Usage: python test_container_free_decode.py VIDEO.mp4 VIDEO.hevc

VIDEO.hevc is the MP4's video track as an Annex B stream (``ffmpeg -c:v copy -bsf:v
hevc_mp4toannexb``): no container and no extradata, the parameter sets travel in-band.
It is split into access units here, one Packet per access unit (pytorch/torchcodec#1835),
decoded on the CPU with VideoPacketDecoder, and compared with VideoDecoder's frames of
the MP4. The same bitstream goes through the same FFmpeg decoder, so they must be equal.
"""

import sys
from fractions import Fraction

import torch
from torchcodec.decoders import ColorConverter, Packet, VideoCodecParameters, VideoDecoder, VideoPacketDecoder

# HEVC NAL unit types (ITU-T H.265 table 7-1) that start a new access unit when they
# follow a picture's slices: VPS, SPS, PPS, access unit delimiter, prefix SEI, and reserved 41-44, 48-55.
_AU_START_TYPES: frozenset[int] = frozenset({32, 33, 34, 35, 39, *range(41, 45), *range(48, 56)})


def nal_units(stream: bytes) -> list[bytes]:
    """Split an Annex B stream at its start codes, keeping each NAL unit's own start code."""
    starts: list[int] = []
    i: int = stream.find(b"\x00\x00\x01")
    while i >= 0:
        # A 4-byte start code 00 00 00 01 belongs to the NAL unit after it.
        starts.append(i - 1 if i > 0 and stream[i - 1] == 0 else i)
        i = stream.find(b"\x00\x00\x01", i + 3)
    return [stream[a:b] for a, b in zip(starts, [*starts[1:], len(stream)])]


def access_units(stream: bytes) -> list[bytes]:
    """Group NAL units into access units (one coded picture and its parameter sets each)."""
    units: list[bytes] = []
    current: list[bytes] = []
    has_slice: bool = False
    for nal in nal_units(stream):
        header: int = nal.index(b"\x00\x00\x01") + 3
        nal_type: int = (nal[header] >> 1) & 0x3F
        is_slice: bool = nal_type < 32
        first_slice_of_picture: bool = is_slice and bool(nal[header + 2] & 0x80)
        if has_slice and (nal_type in _AU_START_TYPES or first_slice_of_picture):
            units.append(b"".join(current))
            current, has_slice = [], False
        current.append(nal)
        has_slice = has_slice or is_slice
    if current:
        units.append(b"".join(current))
    return units


def main(mp4_path: str, hevc_path: str) -> None:
    reference: VideoDecoder = VideoDecoder(mp4_path, device="cpu")
    expected: torch.Tensor = reference[:]

    with open(hevc_path, "rb") as f:
        samples: list[bytes] = access_units(f.read())
    assert len(samples) == len(reference), f"{len(samples)} access units, {len(reference)} frames in the MP4"

    # Only what a caller with bare samples knows: the codec and a time base. No extradata.
    decoder = VideoPacketDecoder(VideoCodecParameters("hevc", time_base=Fraction(1, 30)), device="cpu")
    converter = ColorConverter(device="cpu")
    raw_frames = []
    for index, sample in enumerate(samples):
        raw_frames += decoder.decode(Packet.from_bytes(sample, pts=index))
    raw_frames += decoder.drain()
    frames: torch.Tensor = torch.stack([converter.convert(raw).data for raw in raw_frames])

    assert frames.shape == expected.shape, f"{tuple(frames.shape)} != {tuple(expected.shape)}"
    assert torch.equal(frames, expected), f"max abs diff {(frames.int() - expected.int()).abs().max()}"
    print(f"container-free HEVC decode: {len(samples)} packets -> {tuple(frames.shape)} frames, equal to VideoDecoder")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
