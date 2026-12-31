package com.tacguns;

import com.tacguns.net.FxPacket;
import com.tacguns.net.Network;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.util.RandomSource;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageType;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraftforge.network.PacketDistributor;

import java.util.*;

/** Вся серверная часть: выстрел, урон, перезарядка. */
public final class GunLogic {
    private static final ResourceKey<DamageType> BULLET =
            ResourceKey.create(Registries.DAMAGE_TYPE, new ResourceLocation(TacGuns.MODID, "bullet"));

    // ограничение скорострельности (защита от читов и лагов)
    private static final Map<ServerPlayer, Map<GunType, double[]>> BUCKETS = new WeakHashMap<>();

    private GunLogic() {
    }

    private static boolean rateLimit(ServerPlayer player, GunType type) {
        long now = player.level().getGameTime();
        double cap = type.delay() >= 5 ? 1.3 : 3.0;
        double[] b = BUCKETS.computeIfAbsent(player, p -> new EnumMap<>(GunType.class))
                .computeIfAbsent(type, t -> new double[]{1, now});
        b[0] = Math.min(cap, b[0] + Math.max(0, now - b[1]) / type.delay());
        b[1] = now;
        if (b[0] < 0.9) {
            return false;
        }
        b[0] -= 1;
        return true;
    }

    public static void shoot(ServerPlayer player, float yaw, float pitch, boolean aiming) {
        ItemStack stack = player.getMainHandItem();
        if (!(stack.getItem() instanceof GunItem gun) || player.isSpectator() || !player.isAlive()
                || !Float.isFinite(yaw) || !Float.isFinite(pitch)) {
            return;
        }
        GunType type = gun.type;
        int ammo = GunItem.getAmmo(stack);
        if (ammo <= 0) {
            return;
        }
        if (GunItem.isReloading(stack)) {
            if (type.reload != GunType.Reload.SHELL) {
                return;
            }
            stack.getTag().remove(GunItem.RELOAD_END); // выстрел прерывает дозарядку по одному патрону
        }
        if (!rateLimit(player, type)) {
            return;
        }
        GunItem.setAmmo(stack, ammo - 1);

        ServerLevel level = player.serverLevel();
        RandomSource random = player.getRandom();
        Vec3 eye = player.getEyePosition();
        Vec3 look = Vec3.directionFromRotation(Mth.clamp(pitch, -90, 90), yaw);
        Vec3 right = Vec3.directionFromRotation(0, yaw + 90);
        Vec3 up = right.cross(look).normalize();

        double spread = aiming ? type.spreadAim : type.spreadHip;
        if (player.isSprinting() || !player.onGround()) {
            spread = spread * 1.6 + 0.8;
        } else if (player.isCrouching()) {
            spread *= 0.7;
        }
        // у дробовика дробь разлетается даже в прицеле
        double tan = Math.tan(Math.toRadians(spread));

        List<Vec3> ends = new ArrayList<>();
        Map<Entity, Float> damage = new LinkedHashMap<>();
        for (int i = 0; i < type.pellets; i++) {
            Vec3 dir = look.add(right.scale(random.nextGaussian() * tan * 0.5))
                    .add(up.scale(random.nextGaussian() * tan * 0.5)).normalize();
            ends.add(trace(level, player, type, eye, dir, damage));
        }

        boolean hit = false;
        if (!damage.isEmpty()) {
            DamageSource source = new DamageSource(level.registryAccess()
                    .registryOrThrow(Registries.DAMAGE_TYPE).getHolderOrThrow(BULLET), player);
            for (Map.Entry<Entity, Float> e : damage.entrySet()) {
                Entity target = e.getKey();
                Vec3 motion = target.getDeltaMovement();
                target.invulnerableTime = 0;
                if (target.hurt(source, e.getValue())) {
                    hit = true;
                    // пули не должны отбрасывать как удар мечом
                    target.setDeltaMovement(motion.add(look.x * 0.06, 0.02, look.z * 0.06));
                    target.hurtMarked = true;
                }
            }
        }

        float pitchSound = 0.95f + random.nextFloat() * 0.1f;
        level.playSound(player, player.getX(), player.getEyeY(), player.getZ(),
                TacGuns.getSound("shot_" + type.id), SoundSource.PLAYERS, 4.0f, pitchSound);
        Network.CHANNEL.send(PacketDistributor.TRACKING_ENTITY_AND_SELF.with(() -> player),
                new FxPacket(player.getId(), type, ends, hit));
    }

    private static Vec3 trace(ServerLevel level, ServerPlayer player, GunType type, Vec3 start, Vec3 dir,
                              Map<Entity, Float> damage) {
        Vec3 end = start.add(dir.scale(type.range));
        BlockHitResult block = level.clip(new ClipContext(start, end,
                ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, player));
        if (block.getType() != HitResult.Type.MISS) {
            end = block.getLocation();
        }
        Entity best = null;
        Vec3 bestPos = null;
        double bestDist = start.distanceToSqr(end);
        AABB search = new AABB(start, end).inflate(1.0);
        for (Entity e : level.getEntities(player, search,
                other -> other.isPickable() && !other.isSpectator() && other != player.getVehicle())) {
            Optional<Vec3> clip = e.getBoundingBox().inflate(0.1).clip(start, end);
            if (clip.isPresent() && start.distanceToSqr(clip.get()) < bestDist) {
                bestDist = start.distanceToSqr(clip.get());
                best = e;
                bestPos = clip.get();
            }
        }
        if (best != null) {
            float amount = type.damage;
            if (best instanceof LivingEntity && bestPos.y > best.getEyeY() - 0.25) {
                amount *= type.zoom >= 4 ? 2.0f : 1.5f; // в голову
            }
            double far = Math.sqrt(bestDist) / type.range;
            if (far > 0.5) {
                amount *= (float) (1.0 - (far - 0.5) * 0.6);
            }
            damage.merge(best, amount, Float::sum);
            level.sendParticles(ParticleTypes.DAMAGE_INDICATOR, bestPos.x, bestPos.y, bestPos.z, 2,
                    0.05, 0.05, 0.05, 0.1);
            return bestPos;
        }
        if (block.getType() != HitResult.Type.MISS) {
            BlockPos pos = block.getBlockPos();
            BlockState state = level.getBlockState(pos);
            level.sendParticles(new BlockParticleOption(ParticleTypes.BLOCK, state), end.x, end.y, end.z, 8,
                    0.04, 0.04, 0.04, 0.15);
            level.sendParticles(ParticleTypes.SMOKE, end.x, end.y, end.z, 3, 0.02, 0.02, 0.02, 0.01);
            level.playSound(null, pos, state.getSoundType().getHitSound(), SoundSource.BLOCKS, 0.7f, 1.3f);
        }
        return end;
    }

    // ---------------- перезарядка ----------------

    public static void startReload(ServerPlayer player) {
        ItemStack stack = player.getMainHandItem();
        if (!(stack.getItem() instanceof GunItem gun) || player.isSpectator() || GunItem.isReloading(stack)) {
            return;
        }
        GunType type = gun.type;
        if (GunItem.getAmmo(stack) >= type.magSize || !hasAmmo(player, type)) {
            return;
        }
        nextStep(player, stack, type);
        play(player, type.reload == GunType.Reload.SHELL ? "bolt" : "mag_out", 1.0f);
    }

    private static void nextStep(ServerPlayer player, ItemStack stack, GunType type) {
        CompoundTag tag = stack.getOrCreateTag();
        tag.putLong(GunItem.RELOAD_END, player.level().getGameTime() + type.reloadTicks);
        tag.putInt(GunItem.RELOAD_SEQ, tag.getInt(GunItem.RELOAD_SEQ) + 1);
    }

    static void tickReload(ServerPlayer player, ItemStack stack, GunType type, boolean held) {
        CompoundTag tag = stack.getOrCreateTag();
        long left = tag.getLong(GunItem.RELOAD_END) - player.level().getGameTime();
        if (!held || left < -5 || left > type.reloadTicks) {
            tag.remove(GunItem.RELOAD_END);
            return;
        }
        if (type.reload == GunType.Reload.SHELL) {
            if (left == type.reloadTicks / 3) {
                play(player, "shell_in", 1.0f);
            }
        } else {
            if (left == (int) (type.reloadTicks * 0.35f)) {
                play(player, "mag_in", 1.0f);
            }
            if (left == (int) (type.reloadTicks * 0.15f)) {
                play(player, "bolt", 1.0f);
            }
        }
        if (left > 0) {
            return;
        }
        tag.remove(GunItem.RELOAD_END);
        int ammo = GunItem.getAmmo(stack);
        int need = type.magSize - ammo;
        if (type.reload == GunType.Reload.SHELL) {
            need = Math.min(1, need);
        }
        GunItem.setAmmo(stack, ammo + takeAmmo(player, type, need));
        if (type.reload == GunType.Reload.SHELL && GunItem.getAmmo(stack) < type.magSize && hasAmmo(player, type)) {
            nextStep(player, stack, type);
        }
    }

    private static boolean hasAmmo(ServerPlayer player, GunType type) {
        if (player.getAbilities().instabuild) {
            return true;
        }
        Inventory inv = player.getInventory();
        for (int i = 0; i < inv.getContainerSize(); i++) {
            if (inv.getItem(i).is(TacGuns.AMMO.get(type.ammo).get())) {
                return true;
            }
        }
        return false;
    }

    private static int takeAmmo(ServerPlayer player, GunType type, int need) {
        if (player.getAbilities().instabuild) {
            return need;
        }
        Inventory inv = player.getInventory();
        int taken = 0;
        for (int i = 0; i < inv.getContainerSize() && taken < need; i++) {
            ItemStack s = inv.getItem(i);
            if (s.is(TacGuns.AMMO.get(type.ammo).get())) {
                int n = Math.min(need - taken, s.getCount());
                s.shrink(n);
                taken += n;
            }
        }
        return taken;
    }

    public static void toggleFireMode(ServerPlayer player) {
        ItemStack stack = player.getMainHandItem();
        if (stack.getItem() instanceof GunItem gun && gun.type.mode == GunType.Mode.AUTO) {
            stack.getOrCreateTag().putBoolean(GunItem.SEMI, !GunItem.isSemi(stack));
            play(player, "empty", 1.4f);
        }
    }

    private static void play(ServerPlayer player, String sound, float pitch) {
        player.level().playSound(null, player.getX(), player.getEyeY(), player.getZ(),
                TacGuns.getSound(sound), SoundSource.PLAYERS, 0.8f, pitch);
    }
}
