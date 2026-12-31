package com.tacguns.client;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.tacguns.TacGuns;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.ResourceLocation;
import org.joml.Matrix3f;
import org.joml.Matrix4f;
import org.joml.Vector3f;

import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;

/** 3D-модель из assets/tacguns/meshes: набор подвижных частей и опорных точек. */
public final class Mesh {
    public static final ResourceLocation ATLAS = new ResourceLocation(TacGuns.MODID, "textures/misc/atlas.png");
    private static final Map<String, Mesh> CACHE = new HashMap<>();

    public final Map<String, float[]> parts = new LinkedHashMap<>();
    private final Map<String, Vector3f> anchors = new HashMap<>();
    public final Vector3f min = new Vector3f();
    public final Vector3f max = new Vector3f();

    public static Mesh get(String name) {
        return CACHE.computeIfAbsent(name, Mesh::load);
    }

    public static void clearCache() {
        CACHE.clear();
    }

    private static Mesh load(String name) {
        Mesh mesh = new Mesh();
        ResourceLocation path = new ResourceLocation(TacGuns.MODID, "meshes/" + name + ".json");
        try (Reader reader = new InputStreamReader(
                Minecraft.getInstance().getResourceManager().getResourceOrThrow(path).open(),
                StandardCharsets.UTF_8)) {
            JsonObject root = JsonParser.parseReader(reader).getAsJsonObject();
            for (Map.Entry<String, JsonElement> e : root.getAsJsonObject("parts").entrySet()) {
                JsonArray a = e.getValue().getAsJsonArray();
                float[] data = new float[a.size()];
                for (int i = 0; i < data.length; i++) {
                    data[i] = a.get(i).getAsFloat();
                }
                mesh.parts.put(e.getKey(), data);
            }
            for (Map.Entry<String, JsonElement> e : root.getAsJsonObject("anchors").entrySet()) {
                JsonArray a = e.getValue().getAsJsonArray();
                mesh.anchors.put(e.getKey(),
                        new Vector3f(a.get(0).getAsFloat(), a.get(1).getAsFloat(), a.get(2).getAsFloat()));
            }
            JsonArray b = root.getAsJsonArray("bounds");
            mesh.min.set(b.get(0).getAsFloat(), b.get(1).getAsFloat(), b.get(2).getAsFloat());
            mesh.max.set(b.get(3).getAsFloat(), b.get(4).getAsFloat(), b.get(5).getAsFloat());
        } catch (Exception ex) {
            throw new IllegalStateException("Не удалось загрузить модель " + path, ex);
        }
        return mesh;
    }

    /** Копия опорной точки (её можно изменять). */
    public Vector3f anchor(String name) {
        Vector3f v = anchors.get(name);
        return v == null ? new Vector3f() : new Vector3f(v);
    }

    public void render(String part, PoseStack pose, VertexConsumer out, int light, int overlay) {
        float[] d = parts.get(part);
        if (d == null) {
            return;
        }
        Matrix4f m = pose.last().pose();
        Matrix3f n = pose.last().normal();
        for (int i = 0; i < d.length; i += 8) {
            out.vertex(m, d[i], d[i + 1], d[i + 2])
                    .color(255, 255, 255, 255)
                    .uv(d[i + 6], d[i + 7])
                    .overlayCoords(overlay == 0 ? OverlayTexture.NO_OVERLAY : overlay)
                    .uv2(light)
                    .normal(n, d[i + 3], d[i + 4], d[i + 5])
                    .endVertex();
        }
    }
}
