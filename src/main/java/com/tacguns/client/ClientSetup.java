package com.tacguns.client;

import com.mojang.blaze3d.platform.InputConstants;
import com.tacguns.TacGuns;
import net.minecraft.client.KeyMapping;
import net.minecraft.server.packs.resources.ResourceManagerReloadListener;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.client.event.RegisterClientReloadListenersEvent;
import net.minecraftforge.client.event.RegisterGuiOverlaysEvent;
import net.minecraftforge.client.event.RegisterKeyMappingsEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;
import org.lwjgl.glfw.GLFW;

@Mod.EventBusSubscriber(modid = TacGuns.MODID, value = Dist.CLIENT, bus = Mod.EventBusSubscriber.Bus.MOD)
public final class ClientSetup {
    public static final KeyMapping RELOAD = new KeyMapping("key.tacguns.reload",
            InputConstants.Type.KEYSYM, GLFW.GLFW_KEY_R, "key.categories.tacguns");
    public static final KeyMapping FIRE_MODE = new KeyMapping("key.tacguns.firemode",
            InputConstants.Type.KEYSYM, GLFW.GLFW_KEY_B, "key.categories.tacguns");

    private ClientSetup() {
    }

    @SubscribeEvent
    public static void keys(RegisterKeyMappingsEvent event) {
        event.register(RELOAD);
        event.register(FIRE_MODE);
    }

    @SubscribeEvent
    public static void overlays(RegisterGuiOverlaysEvent event) {
        event.registerAboveAll("gun_hud", Hud::render);
    }

    @SubscribeEvent
    public static void reload(RegisterClientReloadListenersEvent event) {
        event.registerReloadListener((ResourceManagerReloadListener) manager -> Mesh.clearCache());
    }
}
