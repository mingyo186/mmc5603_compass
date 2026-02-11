# Copyright 2025 The mmc5603_compass Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""MMC5603 I2C Driver - 3-axis high-resolution magnetometer (MEMSIC)."""

import random
import time


class FakeMMC5603Driver:
    """Fake driver that generates random magnetic field data without I2C hardware."""

    def __init__(self, **kwargs):
        pass

    def read_all(self):
        """Return (mx, my, mz) in Tesla."""
        mx = random.gauss(25.0e-6, 1.0e-6)
        my = random.gauss(0.0, 1.0e-6)
        mz = random.gauss(-45.0e-6, 1.0e-6)
        return mx, my, mz

    def read_product_id(self) -> int:
        """Return fake Product ID."""
        return 0x10

    def close(self):
        """Release resources."""
        pass


class MMC5603Driver:
    """Low-level I2C driver for MEMSIC MMC5603NJ 3-axis magnetometer."""

    # ── Register Map ──────────────────────────────────────────────
    REG_XOUT0 = 0x00      # Xout[19:12]
    REG_XOUT1 = 0x01      # Xout[11:4]
    REG_YOUT0 = 0x02      # Yout[19:12]
    REG_YOUT1 = 0x03      # Yout[11:4]
    REG_ZOUT0 = 0x04      # Zout[19:12]
    REG_ZOUT1 = 0x05      # Zout[11:4]
    REG_XYZOUT2 = 0x06    # X[3:0] in bits[7:4], Y[3:0] in bits[3:0]
    REG_ZOUT2 = 0x07      # Z[3:0] in bits[7:4]
    REG_STATUS1 = 0x18
    REG_ODR = 0x1A
    REG_CTRL0 = 0x1B
    REG_CTRL1 = 0x1C
    REG_CTRL2 = 0x1D
    REG_PRODUCT_ID = 0x39  # Should return 0x10

    PRODUCT_ID = 0x10

    # ── Bandwidth (measurement time) ─────────────────────────────
    BW_MAP = {
        '6.6ms': 0x00,
        '3.5ms': 0x01,
        '2.0ms': 0x02,
        '1.2ms': 0x03,
    }

    # ── Constants ─────────────────────────────────────────────────
    SENSITIVITY_20BIT = 1024.0    # LSB/Gauss at 20-bit
    OFFSET_20BIT = 524288         # 2^19  (midpoint of 20-bit range)
    GAUSS_TO_TESLA = 1.0e-4       # 1 Gauss = 0.0001 Tesla

    def __init__(self, bus: int = 1, address: int = 0x30,
                 odr: int = 100, bandwidth: str = '6.6ms',
                 auto_set_reset: bool = True):
        from smbus2 import SMBus

        self.address = address
        self.bus = SMBus(bus)
        self._odr = min(odr, 255)
        self._bw = bandwidth
        self._auto_sr = auto_set_reset

        self._verify_product_id()
        self._init_device()

    # ── Product ID verification ──────────────────────────────────
    def _verify_product_id(self):
        pid = self.read_product_id()
        if pid != self.PRODUCT_ID:
            raise RuntimeError(
                f'MMC5603 not found: Product ID=0x{pid:02X} '
                f'(expected 0x{self.PRODUCT_ID:02X})')

    # ── Initialisation ───────────────────────────────────────────
    def _init_device(self):
        # Software reset via CTRL1
        self.bus.write_byte_data(self.address, self.REG_CTRL1, 0x80)
        time.sleep(0.02)

        # Set bandwidth in CTRL1
        bw_bits = self.BW_MAP.get(self._bw, 0x00)
        self.bus.write_byte_data(self.address, self.REG_CTRL1, bw_bits)

        # CTRL0: enable auto set/reset if requested
        ctrl0 = 0x20 if self._auto_sr else 0x00  # Auto_SR_en bit
        self.bus.write_byte_data(self.address, self.REG_CTRL0, ctrl0)

        # Set ODR register
        self.bus.write_byte_data(self.address, self.REG_ODR, self._odr)

        # CTRL2: enable continuous measurement mode, CMM_freq_en
        # Bit 4: CMM_EN=1, Bit 3: CMM_freq_en=1
        self.bus.write_byte_data(self.address, self.REG_CTRL2, 0x18)
        time.sleep(0.01)

    # ── 20-bit burst read ────────────────────────────────────────
    def read_all(self):
        """Read magnetic field and return (mx, my, mz) in Tesla (20-bit)."""
        # Read 9 bytes: Xout0..Zout2 (registers 0x00-0x07, skip 0x08)
        buf = self.bus.read_i2c_block_data(self.address, self.REG_XOUT0, 7)
        # Also read the Z low nibble
        z2 = buf[7] if len(buf) > 7 else self.bus.read_byte_data(
            self.address, self.REG_ZOUT2)

        # Reconstruct 20-bit values
        raw_x = (buf[0] << 12) | (buf[1] << 4) | ((buf[6] >> 4) & 0x0F)
        raw_y = (buf[2] << 12) | (buf[3] << 4) | (buf[6] & 0x0F)
        raw_z = (buf[4] << 12) | (buf[5] << 4) | ((z2 >> 4) & 0x0F)

        # Convert to Gauss then Tesla
        mx = (raw_x - self.OFFSET_20BIT) / self.SENSITIVITY_20BIT
        my = (raw_y - self.OFFSET_20BIT) / self.SENSITIVITY_20BIT
        mz = (raw_z - self.OFFSET_20BIT) / self.SENSITIVITY_20BIT

        mx *= self.GAUSS_TO_TESLA
        my *= self.GAUSS_TO_TESLA
        mz *= self.GAUSS_TO_TESLA

        return mx, my, mz

    def read_product_id(self) -> int:
        """Read Product ID register (should return 0x10)."""
        return self.bus.read_byte_data(self.address, self.REG_PRODUCT_ID)

    def close(self):
        """Disable continuous mode and release I2C bus."""
        try:
            self.bus.write_byte_data(self.address, self.REG_CTRL2, 0x00)
        except Exception:
            pass
        self.bus.close()
