// Kensan Linux 0.0.7 — Ossa Nigra oil_sheen.frag (Qt 6 / Quickshell ShaderEffect -> qsb -> oil_sheen.frag.qsb)
#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 u_pointer;
    float u_time;
};

void main() {
    vec2 uv = qt_TexCoord0;
    float dist = length(uv - u_pointer);
    float fresnel = pow(1.0 - clamp(uv.y, 0.0, 1.0), 4.0) * 0.35;
    float thickness = 320.0 + 180.0 * sin(uv.x * 4.5 + dist * 5.0 + u_time * 0.15);
    vec3 phase = 6.28318 * (2.0 * 1.48 * thickness) / vec3(650.0, 530.0, 450.0) + 3.14159;
    vec3 irid = 0.5 + 0.5 * cos(phase);
    float edgeMask = smoothstep(0.18, 0.0, min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)));
    float sheenMask = clamp(edgeMask * 0.55 + exp(-dist * 4.5) * 0.22, 0.0, 0.65);
    vec3 bitumen = vec3(0.020, 0.027, 0.039);
    vec3 metallic = vec3(0.082, 0.157, 0.184);
    vec3 col = mix(bitumen, metallic, 0.45 + fresnel) + irid * sheenMask * 0.24;
    col += vec3(0.667, 0.725, 0.741) * fresnel * 0.28;
    fragColor = vec4(col, 1.0) * qt_Opacity;
}
