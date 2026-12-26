// Pass mono PCM in ~43 ms blocks. The processor's output stays silent.
class SpeechCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.samples = new Float32Array(2048);
    this.used = 0;
    this.generation = 0;
    this.port.onmessage = (event) => {
      this.used = 0;
      this.generation = event.data;
    };
  }
  process(inputs) {
    const channel = inputs[0][0];
    if (!this.generation || !channel) return true;
    for (let i = 0; i < channel.length; i++) {
      this.samples[this.used++] = channel[i];
      if (this.used === this.samples.length) {
        this.port.postMessage({
          generation: this.generation,
          samples: this.samples,
        });
        this.used = 0;
      }
    }
    return true;
  }
}
registerProcessor("speech-capture", SpeechCapture);
