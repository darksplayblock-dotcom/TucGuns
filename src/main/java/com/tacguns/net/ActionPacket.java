package com.tacguns.net;

import com.tacguns.GunLogic;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerPlayer;
import net.minecraftforge.network.NetworkEvent;

import java.util.function.Supplier;

/** 0 - перезарядка, 1 - смена режима огня. */
public record ActionPacket(int action) {
    public static final int RELOAD = 0;
    public static final int FIRE_MODE = 1;

    public static void encode(ActionPacket p, FriendlyByteBuf buf) {
        buf.writeByte(p.action);
    }

    public static ActionPacket decode(FriendlyByteBuf buf) {
        return new ActionPacket(buf.readByte());
    }

    public static void handle(ActionPacket p, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().enqueueWork(() -> {
            ServerPlayer player = ctx.get().getSender();
            if (player == null) {
                return;
            }
            if (p.action == RELOAD) {
                GunLogic.startReload(player);
            } else if (p.action == FIRE_MODE) {
                GunLogic.toggleFireMode(player);
            }
        });
        ctx.get().setPacketHandled(true);
    }
}
