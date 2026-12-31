package com.tacguns.net;

import com.tacguns.GunLogic;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerPlayer;
import net.minecraftforge.network.NetworkEvent;

import java.util.function.Supplier;

public record ShootPacket(float yaw, float pitch, boolean aiming) {
    public static void encode(ShootPacket p, FriendlyByteBuf buf) {
        buf.writeFloat(p.yaw);
        buf.writeFloat(p.pitch);
        buf.writeBoolean(p.aiming);
    }

    public static ShootPacket decode(FriendlyByteBuf buf) {
        return new ShootPacket(buf.readFloat(), buf.readFloat(), buf.readBoolean());
    }

    public static void handle(ShootPacket p, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().enqueueWork(() -> {
            ServerPlayer player = ctx.get().getSender();
            if (player != null) {
                GunLogic.shoot(player, p.yaw, p.pitch, p.aiming);
            }
        });
        ctx.get().setPacketHandled(true);
    }
}
