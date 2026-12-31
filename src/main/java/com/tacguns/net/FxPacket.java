package com.tacguns.net;

import com.tacguns.GunType;
import com.tacguns.client.ClientEvents;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.world.phys.Vec3;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.fml.DistExecutor;
import net.minecraftforge.network.NetworkEvent;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

/** Трассеры и эффекты выстрела. */
public record FxPacket(int shooter, GunType gun, List<Vec3> ends, boolean hit) {
    public static void encode(FxPacket p, FriendlyByteBuf buf) {
        buf.writeVarInt(p.shooter);
        buf.writeEnum(p.gun);
        buf.writeVarInt(p.ends.size());
        for (Vec3 v : p.ends) {
            buf.writeDouble(v.x);
            buf.writeDouble(v.y);
            buf.writeDouble(v.z);
        }
        buf.writeBoolean(p.hit);
    }

    public static FxPacket decode(FriendlyByteBuf buf) {
        int shooter = buf.readVarInt();
        GunType gun = buf.readEnum(GunType.class);
        int n = Math.min(buf.readVarInt(), 32);
        List<Vec3> ends = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            ends.add(new Vec3(buf.readDouble(), buf.readDouble(), buf.readDouble()));
        }
        return new FxPacket(shooter, gun, ends, buf.readBoolean());
    }

    public static void handle(FxPacket p, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().enqueueWork(() -> DistExecutor.unsafeRunWhenOn(Dist.CLIENT, () -> () -> ClientEvents.handleFx(p)));
        ctx.get().setPacketHandled(true);
    }
}
