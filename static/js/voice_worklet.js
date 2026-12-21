// Real-time Studio Voice Capture AudioWorklet Processor (24,000 Hz PCM @ 100ms Blocks)
// Emits 10 packets/sec (Golden Telecom Standard - lowest network overhead & ping stability)
class VoiceStreamProcessor extends AudioWorkletProcessor {
    constructor() {
        super();
        this.buffer = new Int16Array(2400); // 100ms @ 24,000 Hz
        this.bufferIndex = 0;
        this.inRate = sampleRate || 48000;
        this.ratio = this.inRate / 24000.0;
        this.phase = 0.0;
        this.lastInSample = 0.0;
    }

    process(inputs, outputs, parameters) {
        const input = inputs[0];
        if (!input || !input[0] || input[0].length === 0) return true;
        const channelData = input[0];
        const inLen = channelData.length;

        let pos = this.phase;
        while (pos < inLen) {
            let idx = Math.floor(pos);
            let frac = pos - idx;
            let s0 = (idx < inLen) ? channelData[idx] : this.lastInSample;
            let s1 = (idx + 1 < inLen) ? channelData[idx + 1] : s0;
            let interpolated = s0 + frac * (s1 - s0);

            let s = interpolated * 2.0;
            if (s > 0.85) s = 0.85 + (s - 0.85) * 0.25;
            else if (s < -0.85) s = -0.85 + (s + 0.85) * 0.25;
            s = Math.max(-0.99, Math.min(0.99, s));

            this.buffer[this.bufferIndex++] = s < 0 ? (s * 0x8000) : (s * 0x7FFF);
            if (this.bufferIndex >= 2400) {
                const chunk = this.buffer.slice(0, 2400);
                this.port.postMessage(chunk.buffer, [chunk.buffer]);
                this.bufferIndex = 0;
            }
            pos += this.ratio;
        }
        this.phase = pos - inLen;
        this.lastInSample = channelData[inLen - 1];
        return true;
    }
}

registerProcessor('voice-stream-processor', VoiceStreamProcessor);
