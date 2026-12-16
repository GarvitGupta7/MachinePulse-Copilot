export type SpectrumBin = { frequencyHz: number; amplitude: number };

export function computeAmplitudeSpectrum(
  samples: readonly number[],
  sampleRateHz: number,
): SpectrumBin[] {
  if (!Number.isFinite(sampleRateHz) || sampleRateHz <= 0) {
    throw new RangeError("sample rate must be a positive finite number");
  }
  if (samples.some((sample) => !Number.isFinite(sample))) {
    throw new RangeError("waveform samples must be finite numbers");
  }

  const length = 2 ** Math.floor(Math.log2(samples.length));
  if (length < 32) return [];

  const input = samples.slice(-length);
  const mean = input.reduce((sum, sample) => sum + sample, 0) / length;
  const real = new Float64Array(length);
  const imaginary = new Float64Array(length);
  let windowSum = 0;

  for (let index = 0; index < length; index += 1) {
    const window = 0.5 * (1 - Math.cos((2 * Math.PI * index) / (length - 1)));
    real[index] = (input[index] - mean) * window;
    windowSum += window;
  }

  for (let index = 1, reversed = 0; index < length; index += 1) {
    let bit = length >> 1;
    while (reversed & bit) {
      reversed ^= bit;
      bit >>= 1;
    }
    reversed ^= bit;
    if (index < reversed) {
      [real[index], real[reversed]] = [real[reversed], real[index]];
      [imaginary[index], imaginary[reversed]] = [imaginary[reversed], imaginary[index]];
    }
  }

  for (let blockLength = 2; blockLength <= length; blockLength <<= 1) {
    const angle = (-2 * Math.PI) / blockLength;
    const stepReal = Math.cos(angle);
    const stepImaginary = Math.sin(angle);
    for (let start = 0; start < length; start += blockLength) {
      let factorReal = 1;
      let factorImaginary = 0;
      const halfBlock = blockLength >> 1;
      for (let offset = 0; offset < halfBlock; offset += 1) {
        const even = start + offset;
        const odd = even + halfBlock;
        const productReal = factorReal * real[odd] - factorImaginary * imaginary[odd];
        const productImaginary = factorReal * imaginary[odd] + factorImaginary * real[odd];
        real[odd] = real[even] - productReal;
        imaginary[odd] = imaginary[even] - productImaginary;
        real[even] += productReal;
        imaginary[even] += productImaginary;
        [factorReal, factorImaginary] = [
          factorReal * stepReal - factorImaginary * stepImaginary,
          factorReal * stepImaginary + factorImaginary * stepReal,
        ];
      }
    }
  }

  return Array.from({ length: length / 2 + 1 }, (_, index) => {
    const isEndpoint = index === 0 || index === length / 2;
    const scale = (isEndpoint ? 1 : 2) / windowSum;
    return {
      frequencyHz: (index * sampleRateHz) / length,
      amplitude: Math.hypot(real[index], imaginary[index]) * scale,
    };
  });
}

export function makeSyntheticVibrationWaveform(
  rpm: number,
  rmsMagnitude: number,
  sampleRateHz = 512,
  sampleCount = 512,
): number[] {
  const fundamentalHz = Math.min(Math.max(rpm / 60, 1), sampleRateHz / 4);
  const amplitude = Math.max(rmsMagnitude, 0.01) * Math.SQRT2;
  const normalization = Math.sqrt(0.9 ** 2 + 0.35 ** 2);

  return Array.from({ length: sampleCount }, (_, index) => {
    const time = index / sampleRateHz;
    return (amplitude / normalization) * (
      0.9 * Math.sin(2 * Math.PI * fundamentalHz * time)
      + 0.35 * Math.sin(2 * Math.PI * 2 * fundamentalHz * time)
    );
  });
}
