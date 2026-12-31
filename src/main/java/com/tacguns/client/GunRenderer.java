package com.tacguns.client;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import com.tacguns.*;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.renderer.BlockEntityWithoutLevelRenderer;
import net.minecraft.client.renderer.LightTexture;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.player.PlayerRenderer;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.item.ItemDisplayContext;
import net.minecraft.world.item.ItemStack;
import net.minecraftforge.client.event.RenderHandEvent;
import org.joml.Matrix3f;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;
import org.joml.Vector4f;

/** Рисует оружие в инвентаре, в руках других игроков и от первого лица (с анимациями). */
public class GunRenderer extends BlockEntityWithoutLevelRenderer {
    private static final ResourceLocation FLASH = new ResourceLocation(TacGuns.MODID, "textures/misc/flash.png");
    private static GunRenderer instance;

    public static GunRenderer get() {
        if (instance == null) {
            instance = new GunRenderer();
        }
        return instance;
    }

    private GunRenderer() {
        super(Minecraft.getInstance().getBlockEntityRenderDispatcher(), Minecraft.getInstance().getEntityModels());
    }

    @Override
    public void renderByItem(ItemStack stack, ItemDisplayContext context, PoseStack pose, MultiBufferSource buffers,
                             int light, int overlay) {
        pose.pushPose();
        pose.translate(0.5f, 0.5f, 0.5f);
        if (stack.getItem() instanceof GunItem gun) {
            Mesh mesh = Mesh.get(gun.type.id);
            transform(mesh, context, pose, false);
            VertexConsumer out = buffers.getBuffer(RenderType.entityCutoutNoCull(Mesh.ATLAS));
            for (String part : mesh.parts.keySet()) {
                if (part.equals("mag") && gun.type.reload == GunType.Reload.SHELL) {
                    continue; // патрон в руке виден только во время дозарядки
                }
                mesh.render(part, pose, out, part.equals("glow") ? LightTexture.FULL_BRIGHT : light, overlay);
            }
        } else if (stack.getItem() instanceof AmmoItem ammo) {
            Mesh mesh = Mesh.get(ammo.type.id);
            transform(mesh, context, pose, true);
            mesh.render("body", pose, buffers.getBuffer(RenderType.entityCutoutNoCull(Mesh.ATLAS)), light, overlay);
        }
        pose.popPose();
    }

    private static void transform(Mesh mesh, ItemDisplayContext context, PoseStack pose, boolean ammo) {
        Vector3f size = new Vector3f(mesh.max).sub(mesh.min);
        Vector3f center = new Vector3f(mesh.max).add(mesh.min).mul(0.5f);
        // значок должен помещаться в слот с учётом наклона на 30 градусов
        float fit = ammo ? 0.9f / Math.max(size.x, size.z)
                : 1.05f / Math.max(size.z * 0.866f + size.y * 0.5f, size.z * 0.5f + size.y * 0.866f);
        switch (context) {
            case GUI, FIXED -> {
                if (context == ItemDisplayContext.FIXED) {
                    pose.mulPose(Axis.YP.rotationDegrees(180));
                }
                if (ammo) {
                    pose.mulPose(Axis.ZP.rotationDegrees(-25));
                    pose.mulPose(Axis.YP.rotationDegrees(25));
                    pose.mulPose(Axis.XP.rotationDegrees(90));
                } else {
                    pose.mulPose(Axis.ZP.rotationDegrees(30));
                    pose.mulPose(Axis.YP.rotationDegrees(-90));
                    pose.mulPose(Axis.ZP.rotationDegrees(8));
                }
                pose.scale(fit, fit, fit);
                pose.translate(-center.x, -center.y, -center.z);
            }
            case GROUND -> {
                float s = ammo ? 4f : 1.2f;
                pose.scale(s, s, s);
                pose.translate(-center.x, -center.y + 0.1f / s, -center.z);
            }
            default -> {
                float s = ammo ? 2.5f : 1.05f;
                pose.scale(s, s, s);
                if (ammo) {
                    pose.translate(-center.x, -center.y, -center.z);
                }
                // у оружия начало координат уже в рукояти
            }
        }
    }

    // ------------------------------------------------------------ первое лицо

    private static float smooth(float x) {
        x = Mth.clamp(x, 0, 1);
        return x * x * (3 - 2 * x);
    }

    /** 0 до a, растёт до b, держится 1 до c, падает до d. */
    private static float bump(float x, float a, float b, float c, float d) {
        if (x <= a || x >= d) {
            return 0;
        }
        if (x < b) {
            return smooth((x - a) / (b - a));
        }
        return x <= c ? 1 : 1 - smooth((x - c) / (d - c));
    }

    public void renderFirstPerson(RenderHandEvent event, LocalPlayer player, ItemStack stack, GunItem gun) {
        GunType type = gun.type;
        Mesh mesh = Mesh.get(type.id);
        PoseStack pose = event.getPoseStack();
        MultiBufferSource buffers = event.getMultiBufferSource();
        int light = event.getPackedLight();
        float pt = event.getPartialTick();
        float time = ClientEvents.ticks + pt;
        float shot = time - ClientEvents.lastShot; // тиков после выстрела

        float aim = smooth(Mth.lerp(pt, ClientEvents.prevAim, ClientEvents.aim));
        if (type.scope != null && aim > 0.9f) {
            return; // в оптике оружие не видно
        }
        float scale = type.pistol ? 1.35f : 1.05f;
        Vector3f sight = mesh.anchor("sight");

        Vector3f hip = type.pistol ? new Vector3f(0.17f, -0.17f, -0.50f) : new Vector3f(0.20f, -0.19f, -0.50f);
        Vector3f ads = new Vector3f(0, -sight.y * scale,
                Math.min(-0.26f, -(type.pistol ? 0.44f : 0.30f) - sight.z * scale));
        Vector3f pos = hip.lerp(ads, aim);
        float yaw = 5f * (1 - aim);
        float pitch = 0;
        float roll = 0;

        // доставание, бег, дыхание
        float equip = smooth((time - ClientEvents.equipStart) / 7f);
        pos.y -= (1 - equip) * 0.35f;
        pitch -= (1 - equip) * 35;
        float sprint = smooth(Mth.lerp(pt, ClientEvents.prevSprint, ClientEvents.sprint));
        yaw += sprint * 35;
        pitch -= sprint * 14;
        pos.y -= sprint * 0.05f;
        pos.y += Mth.sin(time * 0.08f) * 0.0025f * (1 - aim);

        // отдача
        float kick = shot >= 0 ? (float) Math.exp(-shot / 1.5f) : 0;
        float power = Math.min(type.recoil, 6f);
        pos.z += kick * (0.022f + power * 0.011f) * (1 - aim * 0.4f);
        pitch += kick * power * 2.2f * (1 - aim * 0.8f);
        roll += kick * power * (ClientEvents.shotCount % 2 == 0 ? 0.7f : -0.7f) * (1 - aim);

        // движение частей
        float slide = 0;
        float boltBack = 0;
        float pumpBack = 0;
        float cylinder = shot < 3 ? (shot / 3f - 1) * 60f : 0;
        float cylinderOut = 0;
        Vector3f magOffset = new Vector3f();
        boolean showMag = type.reload != GunType.Reload.SHELL;
        if (type.mode != GunType.Mode.BOLT && type.mode != GunType.Mode.PUMP && shot >= 0 && shot < 1.6f) {
            slide = Mth.sin(Mth.PI * shot / 1.6f) * 0.038f;
        }
        if (type.pistol && GunItem.getAmmo(stack) == 0 && !GunItem.isReloading(stack)) {
            slide = 0.038f; // затворная задержка
        }
        if (type.mode == GunType.Mode.PUMP) {
            pumpBack = Mth.sin(Mth.PI * Mth.clamp((shot - 4) / 9f, 0, 1)) * 0.085f;
            roll += pumpBack * 80;
        }
        if (type.mode == GunType.Mode.BOLT) {
            float cycle = bump((shot - 4) / (type.delay() - 6), 0, 0.3f, 0.6f, 1);
            boltBack = cycle * 0.075f;
            roll += cycle * 14 * (1 - aim * 0.5f);
            pitch += cycle * 4;
        }

        // перезарядка
        Vector3f left = mesh.anchor("left");
        Vector3f magAnchor = mesh.anchor("mag");
        boolean cartridgeInHand = false;
        float tilt = smooth(Mth.lerp(pt, ClientEvents.prevReloadTilt, ClientEvents.reloadTilt));
        roll += tilt * (type.reload == GunType.Reload.REVOLVER_CYL ? -20 : 24);
        pitch += tilt * 11;
        yaw += tilt * 6;
        pos.y += tilt * 0.03f;
        pos.x -= tilt * 0.04f;

        if (ClientEvents.reloading) {
            float p = Mth.clamp((time - ClientEvents.reloadStart) / type.reloadTicks, 0, 1);
            if (type.reload == GunType.Reload.MAG) {
                float down = bump(p, 0.18f, 0.38f, 0.48f, 0.68f);
                magOffset.set(-0.06f * down, -0.42f * down, 0.03f * down);
                showMag = p < 0.4f || p > 0.46f;
                float follow = bump(p, 0.06f, 0.18f, 0.68f, 0.8f);
                left.lerp(new Vector3f(magAnchor).add(magOffset), follow);
                // удар по магазину и взведение затвора
                pos.y += bump(p, 0.66f, 0.69f, 0.69f, 0.74f) * 0.018f;
                float rack = bump(p, 0.78f, 0.84f, 0.86f, 0.92f);
                boltBack = rack * 0.05f;
                slide = rack * 0.04f;
            } else if (type.reload == GunType.Reload.SHELL) {
                float in = smooth(p / 0.7f);
                Vector3f from = new Vector3f(magAnchor).add(-0.08f, -0.28f, 0.06f);
                left.set(from.lerp(new Vector3f(magAnchor).add(-0.02f, -0.03f, 0), in));
                magOffset.set(left).sub(magAnchor).add(0.02f, 0.035f, 0);
                showMag = p < 0.75f;
                if (type.mode == GunType.Mode.BOLT) {
                    boltBack = 0.075f;
                }
            } else {
                cylinderOut = bump(p, 0.06f, 0.2f, 0.78f, 0.92f);
                float in = bump(p, 0.2f, 0.5f, 0.6f, 0.85f);
                Vector3f from = new Vector3f(magAnchor).add(-0.1f, -0.3f, 0.05f);
                left.set(from.lerp(mesh.anchor("cyl").add(-0.05f, 0, 0.05f), in));
                cartridgeInHand = p > 0.22f && p < 0.62f;
                cylinder = p > 0.8f ? (p - 0.8f) * 1800 : 0;
            }
        }
        left.z += pumpBack;

        pose.pushPose();
        pose.translate(pos.x, pos.y, pos.z);
        pose.mulPose(Axis.YP.rotationDegrees(yaw));
        pose.mulPose(Axis.XP.rotationDegrees(pitch));
        pose.mulPose(Axis.ZP.rotationDegrees(roll));
        pose.scale(scale, scale, scale);

        VertexConsumer out = buffers.getBuffer(RenderType.entityCutoutNoCull(Mesh.ATLAS));
        for (String part : mesh.parts.keySet()) {
            pose.pushPose();
            int partLight = light;
            switch (part) {
                case "slide" -> pose.translate(0, 0, slide);
                case "bolt" -> pose.translate(0, 0, Math.max(boltBack, slide * 0.8f));
                case "pump" -> pose.translate(0, 0, pumpBack);
                case "mag" -> pose.translate(magOffset.x, magOffset.y, magOffset.z);
                case "cyl" -> {
                    Vector3f axis = mesh.anchor("cyl");
                    pose.translate(-0.038f * cylinderOut, -0.018f * cylinderOut, 0);
                    pose.translate(axis.x, axis.y, axis.z);
                    pose.mulPose(Axis.ZP.rotationDegrees(cylinder));
                    pose.translate(-axis.x, -axis.y, -axis.z);
                }
                case "glow" -> partLight = LightTexture.FULL_BRIGHT;
                default -> {
                }
            }
            if (!part.equals("mag") || showMag) {
                mesh.render(part, pose, out, partLight, OverlayTexture.NO_OVERLAY);
            }
            pose.popPose();
        }

        // положение рук в координатах камеры (ещё с учётом всех поворотов оружия)
        Matrix4f gunMatrix = new Matrix4f().translation(pos)
                .rotate(Axis.YP.rotationDegrees(yaw))
                .rotate(Axis.XP.rotationDegrees(pitch))
                .rotate(Axis.ZP.rotationDegrees(roll))
                .scale(scale);
        Vector3f rightHand = point(gunMatrix, new Vector3f(0.004f, -0.028f, 0.01f));
        Vector3f leftHand = point(gunMatrix, left.add(-0.01f, -0.017f, 0));

        // вспышка у дула
        if (shot >= 0 && shot < 1.2f) {
            Vector3f muzzle = mesh.anchor("muzzle");
            float s = (type.pistol ? 0.055f : 0.085f) * (type.pellets > 1 || power > 4 ? 1.5f : 1f);
            pose.pushPose();
            pose.translate(muzzle.x, muzzle.y, muzzle.z - 0.02f);
            pose.mulPose(Axis.ZP.rotationDegrees(ClientEvents.shotCount * 67 % 360));
            VertexConsumer flash = buffers.getBuffer(RenderType.eyes(FLASH));
            quad(pose, flash, new Vector3f(s, 0, 0), new Vector3f(0, s, 0));
            pose.translate(0, 0, -s * 1.2f);
            quad(pose, flash, new Vector3f(0, 0, s * 1.6f), new Vector3f(0, s * 0.5f, 0));
            quad(pose, flash, new Vector3f(0, 0, -s * 1.6f), new Vector3f(0, s * 0.5f, 0));
            quad(pose, flash, new Vector3f(0, 0, s * 1.6f), new Vector3f(s * 0.5f, 0, 0));
            quad(pose, flash, new Vector3f(0, 0, -s * 1.6f), new Vector3f(s * 0.5f, 0, 0));
            pose.popPose();
        }
        pose.popPose();

        renderArm(pose, buffers, light, player, rightHand, new Vector3f(-0.22f, 0.50f, -0.84f), true);
        renderArm(pose, buffers, light, player, leftHand, new Vector3f(0.50f, 0.46f, -0.73f), false);

        if (cartridgeInHand) {
            Mesh ammo = Mesh.get(type.ammo.id);
            pose.pushPose();
            pose.translate(leftHand.x, leftHand.y + 0.03f, leftHand.z - 0.02f);
            pose.scale(1.3f, 1.3f, 1.3f);
            ammo.render("body", pose, buffers.getBuffer(RenderType.entityCutoutNoCull(Mesh.ATLAS)), light,
                    OverlayTexture.NO_OVERLAY);
            pose.popPose();
        }
    }

    private static Vector3f point(Matrix4f m, Vector3f v) {
        Vector4f r = m.transform(new Vector4f(v, 1));
        return new Vector3f(r.x, r.y, r.z);
    }

    private static void renderArm(PoseStack pose, MultiBufferSource buffers, int light, AbstractClientPlayer player,
                                  Vector3f hand, Vector3f direction, boolean rightArm) {
        if (player.isInvisible()) {
            return;
        }
        EntityRenderer<? super AbstractClientPlayer> renderer =
                Minecraft.getInstance().getEntityRenderDispatcher().getRenderer(player);
        if (!(renderer instanceof PlayerRenderer playerRenderer)) {
            return;
        }
        pose.pushPose();
        pose.translate(hand.x, hand.y, hand.z);
        pose.mulPose(new Quaternionf().rotationTo(new Vector3f(0, 1, 0), direction.normalize()));
        pose.scale(0.34f, 0.34f, 0.34f);
        pose.translate(rightArm ? 6 / 16f : -6 / 16f, -11 / 16f, 0);
        if (rightArm) {
            playerRenderer.renderRightHand(pose, buffers, light, player);
        } else {
            playerRenderer.renderLeftHand(pose, buffers, light, player);
        }
        pose.popPose();
    }

    private static void quad(PoseStack pose, VertexConsumer out, Vector3f a, Vector3f b) {
        Matrix4f m = pose.last().pose();
        Matrix3f n = pose.last().normal();
        float[][] c = {{-1, -1, 0, 1}, {1, -1, 1, 1}, {1, 1, 1, 0}, {-1, 1, 0, 0}};
        for (float[] v : c) {
            out.vertex(m, a.x * v[0] + b.x * v[1], a.y * v[0] + b.y * v[1], a.z * v[0] + b.z * v[1])
                    .color(255, 255, 255, 255)
                    .uv(v[2], v[3])
                    .overlayCoords(OverlayTexture.NO_OVERLAY)
                    .uv2(LightTexture.FULL_BRIGHT)
                    .normal(n, 0, 1, 0)
                    .endVertex();
        }
    }
}
