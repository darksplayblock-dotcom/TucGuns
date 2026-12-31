package com.tacguns.client;

import com.tacguns.*;
import com.tacguns.net.ActionPacket;
import com.tacguns.net.FxPacket;
import com.tacguns.net.Network;
import com.tacguns.net.ShootPacket;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.resources.sounds.SimpleSoundInstance;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.util.Mth;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.Vec3;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.client.event.*;
import net.minecraftforge.client.gui.overlay.VanillaGuiOverlay;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

/** Управление, стрельба и анимационное состояние локального игрока. */
@Mod.EventBusSubscriber(modid = TacGuns.MODID, value = Dist.CLIENT)
public final class ClientEvents {
    static int ticks;
    static int lastShot = -1000;
    static int shotCount;
    static int equipStart = -1000;
    static int hitMarker = -1000;
    static float aim, prevAim;
    static float sprint, prevSprint;
    static float reloadTilt, prevReloadTilt;
    static boolean reloading;
    static int reloadStart;

    private static int reloadSeq = -1;
    private static float cooldown;
    private static boolean wasAttack;
    private static int heldSlot = -1;
    private static GunType heldType;
    private static int cycleAt = -1;
    private static float lastYaw, lastPitch;
    private static boolean scopedLastFrame;

    private ClientEvents() {
    }

    private static GunItem gunOf(Player player) {
        return player != null && player.getMainHandItem().getItem() instanceof GunItem gun ? gun : null;
    }

    private static void sound(String name, float pitch, float volume) {
        Minecraft.getInstance().getSoundManager()
                .play(SimpleSoundInstance.forUI(TacGuns.getSound(name), pitch, volume));
    }

    @SubscribeEvent
    public static void clientTick(TickEvent.ClientTickEvent event) {
        if (event.phase != TickEvent.Phase.END) {
            return;
        }
        Minecraft mc = Minecraft.getInstance();
        LocalPlayer player = mc.player;
        if (player == null || mc.level == null) {
            Effects.clear();
            heldType = null;
            return;
        }
        if (mc.isPaused()) {
            return;
        }
        ticks++;
        Effects.tick(mc.level);
        prevAim = aim;
        prevSprint = sprint;
        prevReloadTilt = reloadTilt;
        cooldown = Math.max(-1, cooldown - 1);

        GunItem gun = gunOf(player);
        if (gun == null) {
            heldType = null;
            aim = sprint = reloadTilt = 0;
            reloading = false;
            wasAttack = mc.options.keyAttack.isDown();
            drainKeys();
            return;
        }
        ItemStack stack = player.getMainHandItem();
        GunType type = gun.type;
        if (type != heldType || player.getInventory().selected != heldSlot) {
            heldType = type;
            heldSlot = player.getInventory().selected;
            equipStart = ticks;
            cooldown = 6;
            aim = reloadTilt = 0;
            lastShot = -1000;
            cycleAt = -1;
            reloadSeq = -1;
        }

        reloading = GunItem.isReloading(stack);
        if (reloading) {
            int seq = stack.getTag().getInt(GunItem.RELOAD_SEQ);
            if (seq != reloadSeq) {
                reloadSeq = seq;
                reloadStart = ticks;
            }
        }

        boolean canAct = mc.screen == null && !player.isSpectator() && player.isAlive();
        while (ClientSetup.RELOAD.consumeClick()) {
            if (canAct) {
                Network.CHANNEL.sendToServer(new ActionPacket(ActionPacket.RELOAD));
            }
        }
        while (ClientSetup.FIRE_MODE.consumeClick()) {
            if (canAct) {
                Network.CHANNEL.sendToServer(new ActionPacket(ActionPacket.FIRE_MODE));
            }
        }

        boolean aiming = canAct && mc.options.keyUse.isDown() && !reloading;
        if (aiming) {
            player.setSprinting(false);
        }
        aim = Mth.approach(aim, aiming ? 1 : 0, 0.25f);
        boolean running = player.isSprinting() && !reloading && ticks - lastShot > 10;
        sprint = Mth.approach(sprint, running ? 1 : 0, 0.2f);
        reloadTilt = Mth.approach(reloadTilt, reloading && ticks - reloadStart < type.reloadTicks - 4
                || reloading && type.reload == GunType.Reload.SHELL ? 1 : 0, 0.2f);

        // передёргивание помпы / затвора после выстрела
        if (ticks == cycleAt) {
            sound(type.mode == GunType.Mode.PUMP ? "pump" : "bolt", 1f, 0.8f);
            eject(player, type);
        }

        boolean attack = canAct && mc.options.keyAttack.isDown();
        if (attack && ticks - equipStart >= 5) {
            boolean auto = type.mode == GunType.Mode.AUTO && !GunItem.isSemi(stack);
            if (auto || !wasAttack) {
                if (GunItem.getAmmo(stack) <= 0) {
                    if (!wasAttack) {
                        sound("empty", 1f, 0.8f);
                        if (!reloading) {
                            Network.CHANNEL.sendToServer(new ActionPacket(ActionPacket.RELOAD));
                        }
                    }
                } else if (cooldown <= 0 && (!reloading || type.reload == GunType.Reload.SHELL)) {
                    fire(player, stack, type);
                }
            }
        }
        wasAttack = attack;
    }

    private static void drainKeys() {
        while (ClientSetup.RELOAD.consumeClick()) {
            // без оружия клавиша ничего не делает
        }
        while (ClientSetup.FIRE_MODE.consumeClick()) {
            // то же самое
        }
    }

    private static void fire(LocalPlayer player, ItemStack stack, GunType type) {
        cooldown += type.delay();
        lastShot = ticks;
        shotCount++;
        player.setSprinting(false);
        Network.CHANNEL.sendToServer(new ShootPacket(player.getYRot(), player.getXRot(), aim > 0.7f));
        GunItem.setAmmo(stack, GunItem.getAmmo(stack) - 1); // предсказание, сервер подтвердит

        sound("shot_" + type.id, 0.95f + player.getRandom().nextFloat() * 0.1f, 1.0f);

        float power = type.recoil * (1 - aim * 0.4f) * (player.isCrouching() ? 0.75f : 1f);
        float dPitch = -power * 0.75f;
        float dYaw = (player.getRandom().nextFloat() - 0.5f) * power * 0.6f;
        player.setXRot(Mth.clamp(player.getXRot() + dPitch, -90, 90));
        player.setYRot(player.getYRot() + dYaw);
        lastPitch += dPitch;
        lastYaw += dYaw;

        Vec3 muzzle = muzzlePosition(player, aim);
        Vec3 look = player.getLookAngle();
        for (int i = 0; i < (type.recoil > 3 ? 4 : 1); i++) {
            player.level().addParticle(ParticleTypes.SMOKE, muzzle.x, muzzle.y, muzzle.z,
                    look.x * 0.04, 0.015, look.z * 0.04);
        }

        if (type.mode == GunType.Mode.PUMP) {
            cycleAt = ticks + 6;
        } else if (type.mode == GunType.Mode.BOLT) {
            cycleAt = ticks + 10;
        } else if (type.reload != GunType.Reload.REVOLVER_CYL) {
            eject(player, type);
        }
    }

    private static Vec3 muzzlePosition(Entity shooter, float aiming) {
        Vec3 look = shooter.getLookAngle();
        Vec3 right = Vec3.directionFromRotation(0, shooter.getYRot() + 90);
        return shooter.getEyePosition().add(look.scale(0.9)).add(right.scale(0.22 * (1 - aiming)))
                .add(0, -0.14 * (1 - aiming) - 0.06, 0);
    }

    private static void eject(Player player, GunType type) {
        Vec3 look = player.getLookAngle();
        Vec3 right = Vec3.directionFromRotation(0, player.getYRot() + 90);
        Vec3 pos = player.getEyePosition().add(look.scale(0.5)).add(right.scale(0.2)).add(0, -0.18, 0);
        float r = player.getRandom().nextFloat();
        Vec3 velocity = right.scale(0.14 + r * 0.06).add(0, 0.14 + r * 0.05, 0)
                .add(look.scale(-0.02)).add(player.getDeltaMovement().multiply(1, 0, 1));
        Effects.casing(pos, velocity, type, player.getYRot());
    }

    public static void handleFx(FxPacket p) {
        Minecraft mc = Minecraft.getInstance();
        if (mc.level == null || mc.player == null) {
            return;
        }
        Entity shooter = mc.level.getEntity(p.shooter());
        if (shooter == null) {
            return;
        }
        boolean own = shooter == mc.player;
        Vec3 start = muzzlePosition(shooter, own ? aim : 0);
        for (Vec3 end : p.ends()) {
            Effects.tracer(start, end);
        }
        if (own) {
            if (p.hit()) {
                hitMarker = ticks;
                sound("hit", 1f, 0.6f);
            }
        } else {
            for (int i = 0; i < 4; i++) {
                mc.level.addParticle(ParticleTypes.FLAME, start.x, start.y, start.z, 0, 0.005, 0);
                mc.level.addParticle(ParticleTypes.SMOKE, start.x, start.y, start.z, 0, 0.02, 0);
            }
            if (shooter instanceof Player other && p.gun().reload != GunType.Reload.REVOLVER_CYL) {
                eject(other, p.gun());
            }
        }
    }

    // ---------------- ввод ----------------

    @SubscribeEvent
    public static void interaction(InputEvent.InteractionKeyMappingTriggered event) {
        if (gunOf(Minecraft.getInstance().player) == null) {
            return;
        }
        if (event.isAttack() || event.isUseItem() && event.getHand() == InteractionHand.OFF_HAND) {
            event.setCanceled(true);
            event.setSwingHand(false);
        }
    }

    @SubscribeEvent
    public static void movement(MovementInputUpdateEvent event) {
        if (aim > 0.5f) {
            event.getInput().leftImpulse *= 0.6f;
            event.getInput().forwardImpulse *= 0.6f;
        }
    }

    // ---------------- камера и отрисовка ----------------

    @SubscribeEvent
    public static void fov(ViewportEvent.ComputeFov event) {
        GunItem gun = gunOf(Minecraft.getInstance().player);
        if (gun != null && event.usedConfiguredFov()) {
            float a = Mth.lerp((float) event.getPartialTick(), prevAim, aim);
            event.setFOV(event.getFOV() / Mth.lerp(a, 1, gun.type.zoom));
        }
    }

    /** Снижение чувствительности мыши при большом увеличении. */
    @SubscribeEvent
    public static void sensitivity(TickEvent.RenderTickEvent event) {
        LocalPlayer player = Minecraft.getInstance().player;
        if (event.phase != TickEvent.Phase.START || player == null) {
            return;
        }
        GunItem gun = gunOf(player);
        boolean scoped = gun != null && gun.type.zoom >= 2 && aim > 0.5f;
        if (scoped && scopedLastFrame) {
            float factor = 1.4f / gun.type.zoom;
            float dy = player.getYRot() - lastYaw;
            float dp = player.getXRot() - lastPitch;
            if (Math.abs(dy) < 60 && Math.abs(dp) < 60) {
                float fixYaw = dy * (factor - 1);
                float fixPitch = dp * (factor - 1);
                player.setYRot(player.getYRot() + fixYaw);
                player.yRotO += fixYaw;
                player.setXRot(player.getXRot() + fixPitch);
                player.xRotO += fixPitch;
            }
        }
        lastYaw = player.getYRot();
        lastPitch = player.getXRot();
        scopedLastFrame = scoped;
    }

    @SubscribeEvent
    public static void renderHand(RenderHandEvent event) {
        LocalPlayer player = Minecraft.getInstance().player;
        GunItem gun = gunOf(player);
        if (gun == null) {
            return;
        }
        event.setCanceled(true); // обе руки рисуем сами
        if (event.getHand() == InteractionHand.MAIN_HAND) {
            GunRenderer.get().renderFirstPerson(event, player, player.getMainHandItem(), gun);
        }
    }

    @SubscribeEvent
    public static void renderWorld(RenderLevelStageEvent event) {
        if (event.getStage() == RenderLevelStageEvent.Stage.AFTER_PARTICLES) {
            Effects.render(event);
        }
    }

    @SubscribeEvent
    public static void hideCrosshair(RenderGuiOverlayEvent.Pre event) {
        if (event.getOverlay().id().equals(VanillaGuiOverlay.CROSSHAIR.id())
                && gunOf(Minecraft.getInstance().player) != null) {
            event.setCanceled(true);
        }
    }
}
