package com.tacguns.client;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import com.tacguns.GunType;
import com.tacguns.TacGuns;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.client.renderer.LightTexture;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.client.resources.sounds.SimpleSoundInstance;
import net.minecraft.core.BlockPos;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.RandomSource;
import net.minecraft.world.phys.Vec3;
import net.minecraftforge.client.event.RenderLevelStageEvent;
import org.joml.Matrix3f;
import org.joml.Matrix4f;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

/** Трассеры и вылетающие 3D-гильзы. */
public final class Effects {
    private static final ResourceLocation WHITE = new ResourceLocation(TacGuns.MODID, "textures/misc/white.png");
    private static final List<Tracer> TRACERS = new ArrayList<>();
    private static final List<Casing> CASINGS = new ArrayList<>();

    private Effects() {
    }

    private static final class Tracer {
        final Vec3 start;
        final Vec3 end;
        int age;

        Tracer(Vec3 start, Vec3 end) {
            this.start = start;
            this.end = end;
        }
    }

    private static final class Casing {
        Vec3 pos;
        Vec3 old;
        Vec3 velocity;
        final GunType gun;
        float spin;
        float oldSpin;
        final float heading;
        int age;
        boolean landed;

        Casing(Vec3 pos, Vec3 velocity, GunType gun, float heading) {
            this.pos = pos;
            this.old = pos;
            this.velocity = velocity;
            this.gun = gun;
            this.heading = heading;
        }
    }

    public static void clear() {
        TRACERS.clear();
        CASINGS.clear();
    }

    public static void tracer(Vec3 start, Vec3 end) {
        if (start.distanceToSqr(end) > 4) {
            TRACERS.add(new Tracer(start, end));
        }
    }

    public static void casing(Vec3 pos, Vec3 velocity, GunType gun, float yaw) {
        if (CASINGS.size() > 120) {
            CASINGS.remove(0);
        }
        CASINGS.add(new Casing(pos, velocity, gun, yaw));
    }

    public static void tick(ClientLevel level) {
        TRACERS.removeIf(t -> ++t.age > 1 + t.start.distanceTo(t.end) / 14);
        RandomSource random = level.random;
        for (Iterator<Casing> it = CASINGS.iterator(); it.hasNext(); ) {
            Casing c = it.next();
            c.old = c.pos;
            c.oldSpin = c.spin;
            if (++c.age > 100) {
                it.remove();
                continue;
            }
            if (c.landed) {
                continue;
            }
            c.velocity = c.velocity.add(0, -0.045, 0).scale(0.98);
            Vec3 next = c.pos.add(c.velocity);
            BlockPos at = BlockPos.containing(next);
            var shape = level.getBlockState(at).getCollisionShape(level, at);
            if (!shape.isEmpty() && shape.bounds().move(at).contains(next)) {
                if (Math.abs(c.velocity.y) > 0.07) {
                    Minecraft.getInstance().getSoundManager().play(new SimpleSoundInstance(
                            TacGuns.getSound("casing"), SoundSource.PLAYERS, 0.3f,
                            0.9f + random.nextFloat() * 0.3f, random, next.x, next.y, next.z));
                    c.velocity = new Vec3(c.velocity.x * 0.5, -c.velocity.y * 0.35, c.velocity.z * 0.5);
                } else {
                    c.landed = true;
                }
            } else {
                c.pos = next;
                c.spin += 55;
            }
        }
    }

    public static void render(RenderLevelStageEvent event) {
        Minecraft mc = Minecraft.getInstance();
        if (mc.level == null || (TRACERS.isEmpty() && CASINGS.isEmpty())) {
            return;
        }
        float pt = event.getPartialTick();
        Vec3 cam = event.getCamera().getPosition();
        PoseStack pose = event.getPoseStack();
        MultiBufferSource.BufferSource buffers = mc.renderBuffers().bufferSource();
        pose.pushPose();
        pose.translate(-cam.x, -cam.y, -cam.z);

        RenderType casingType = RenderType.entityCutoutNoCull(Mesh.ATLAS);
        VertexConsumer out = buffers.getBuffer(casingType);
        for (Casing c : CASINGS) {
            Vec3 p = c.old.lerp(c.pos, pt);
            int light = LevelRenderer.getLightColor(mc.level, BlockPos.containing(p));
            pose.pushPose();
            pose.translate(p.x, p.y + 0.008, p.z);
            pose.mulPose(Axis.YP.rotationDegrees(-c.heading));
            pose.mulPose(Axis.XP.rotationDegrees(c.landed ? 0 : c.oldSpin + (c.spin - c.oldSpin) * pt));
            pose.scale(1.4f, 1.4f, 1.4f);
            Mesh.get(c.gun.ammo.id).render("casing", pose, out, light, OverlayTexture.NO_OVERLAY);
            pose.popPose();
        }
        buffers.endBatch(casingType);

        RenderType glow = RenderType.eyes(WHITE);
        VertexConsumer lines = buffers.getBuffer(glow);
        for (Tracer t : TRACERS) {
            Vec3 path = t.end.subtract(t.start);
            double length = path.length();
            Vec3 dir = path.scale(1 / length);
            double head = Math.min(length, (t.age + pt) * 14);
            double tail = Math.max(0, head - 7);
            if (head - tail < 0.1) {
                continue;
            }
            Vec3 a = t.start.add(dir.scale(tail));
            Vec3 b = t.start.add(dir.scale(head));
            Vec3 side = dir.cross(a.subtract(cam)).normalize().scale(0.012);
            Matrix4f m = pose.last().pose();
            Matrix3f n = pose.last().normal();
            vertex(lines, m, n, a.add(side), 120, 60, 10);
            vertex(lines, m, n, a.subtract(side), 120, 60, 10);
            vertex(lines, m, n, b.subtract(side), 255, 220, 120);
            vertex(lines, m, n, b.add(side), 255, 220, 120);
            // обратная сторона
            vertex(lines, m, n, b.add(side), 255, 220, 120);
            vertex(lines, m, n, b.subtract(side), 255, 220, 120);
            vertex(lines, m, n, a.subtract(side), 120, 60, 10);
            vertex(lines, m, n, a.add(side), 120, 60, 10);
        }
        buffers.endBatch(glow);
        pose.popPose();
    }

    private static void vertex(VertexConsumer out, Matrix4f m, Matrix3f n, Vec3 p, int r, int g, int b) {
        out.vertex(m, (float) p.x, (float) p.y, (float) p.z).color(r, g, b, 255).uv(0.5f, 0.5f)
                .overlayCoords(OverlayTexture.NO_OVERLAY).uv2(LightTexture.FULL_BRIGHT)
                .normal(n, 0, 1, 0).endVertex();
    }
}
