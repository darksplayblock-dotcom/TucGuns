package com.tacguns.net;

import com.tacguns.TacGuns;
import net.minecraft.resources.ResourceLocation;
import net.minecraftforge.network.NetworkDirection;
import net.minecraftforge.network.NetworkRegistry;
import net.minecraftforge.network.simple.SimpleChannel;

import java.util.Optional;

public final class Network {
    private static final String VERSION = "1";
    public static final SimpleChannel CHANNEL = NetworkRegistry.newSimpleChannel(
            new ResourceLocation(TacGuns.MODID, "main"), () -> VERSION, VERSION::equals, VERSION::equals);

    private Network() {
    }

    public static void register() {
        Optional<NetworkDirection> toServer = Optional.of(NetworkDirection.PLAY_TO_SERVER);
        CHANNEL.registerMessage(0, ShootPacket.class, ShootPacket::encode, ShootPacket::decode,
                ShootPacket::handle, toServer);
        CHANNEL.registerMessage(1, ActionPacket.class, ActionPacket::encode, ActionPacket::decode,
                ActionPacket::handle, toServer);
        CHANNEL.registerMessage(2, FxPacket.class, FxPacket::encode, FxPacket::decode,
                FxPacket::handle, Optional.of(NetworkDirection.PLAY_TO_CLIENT));
    }
}
