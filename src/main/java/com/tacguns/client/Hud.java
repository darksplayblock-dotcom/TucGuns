package com.tacguns.client;

import com.mojang.blaze3d.systems.RenderSystem;
import com.tacguns.*;
import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraftforge.client.gui.overlay.ForgeGui;

/** Прицел, оптика, счётчик патронов. */
public final class Hud {
    private Hud() {
    }

    public static void render(ForgeGui gui, GuiGraphics g, float pt, int width, int height) {
        Minecraft mc = Minecraft.getInstance();
        LocalPlayer player = mc.player;
        if (player == null || mc.options.hideGui || player.isSpectator()
                || !(player.getMainHandItem().getItem() instanceof GunItem gun)) {
            return;
        }
        ItemStack stack = player.getMainHandItem();
        GunType type = gun.type;
        float aim = Mth.lerp(pt, ClientEvents.prevAim, ClientEvents.aim);
        int cx = width / 2;
        int cy = height / 2;
        boolean firstPerson = mc.options.getCameraType() == CameraType.FIRST_PERSON;

        if (type.scope != null && aim > 0.9f && firstPerson) {
            int left = cx - height / 2;
            g.fill(0, 0, left, height, 0xFF000000);
            g.fill(left + height, 0, width, height, 0xFF000000);
            RenderSystem.enableBlend();
            g.blit(new ResourceLocation(TacGuns.MODID, "textures/gui/" + type.scope + ".png"),
                    left, 0, height, height, 0, 0, 512, 512, 512, 512);
            RenderSystem.disableBlend();
        } else if (aim < 0.5f) {
            float since = ClientEvents.ticks + pt - ClientEvents.lastShot;
            float bloom = since >= 0 ? (float) Math.exp(-since / 3f) * 5 : 0;
            int gap = 2 + (int) (type.spreadHip * 1.6f + bloom + (player.isSprinting() ? 5 : 0));
            int color = 0xE0FFFFFF;
            g.fill(cx - gap - 5, cy, cx - gap, cy + 1, color);
            g.fill(cx + gap + 1, cy, cx + gap + 6, cy + 1, color);
            g.fill(cx, cy - gap - 5, cx + 1, cy - gap, color);
            g.fill(cx, cy + gap + 1, cx + 1, cy + gap + 6, color);
            g.fill(cx, cy, cx + 1, cy + 1, color);
        }

        if (ClientEvents.ticks - ClientEvents.hitMarker < 5) {
            for (int i = 3; i < 7; i++) {
                g.fill(cx - i, cy - i, cx - i + 1, cy - i + 1, 0xFFFF4040);
                g.fill(cx + i, cy - i, cx + i + 1, cy - i + 1, 0xFFFF4040);
                g.fill(cx - i, cy + i, cx - i + 1, cy + i + 1, 0xFFFF4040);
                g.fill(cx + i, cy + i, cx + i + 1, cy + i + 1, 0xFFFF4040);
            }
        }

        Font font = mc.font;
        Item ammoItem = TacGuns.AMMO.get(type.ammo).get();
        int reserve = 0;
        for (ItemStack s : player.getInventory().items) {
            if (s.is(ammoItem)) {
                reserve += s.getCount();
            }
        }
        String reserveText = player.getAbilities().instabuild ? "∞" : String.valueOf(reserve);
        String ammoText = GunItem.getAmmo(stack) + " / " + reserveText;
        String mode = type.mode == GunType.Mode.AUTO && GunItem.isSemi(stack) ? "semi"
                : type.mode.name().toLowerCase(java.util.Locale.ROOT);
        int x = width - 130;
        int y = height - 46;
        g.fill(x - 6, y - 4, width - 6, height - 6, 0x80000000);
        g.drawString(font, stack.getHoverName(), x, y, 0xFFFFFFFF);
        g.renderItem(new ItemStack(ammoItem), x - 1, y + 11);
        g.drawString(font, ammoText, x + 20, y + 15,
                GunItem.getAmmo(stack) <= type.magSize / 5 ? 0xFFFF5555 : 0xFFFFD060);
        g.drawString(font, Component.translatable("hud.tacguns." + mode), x, y + 29, 0xFFAAAAAA);

        if (ClientEvents.reloading) {
            float p = Mth.clamp((ClientEvents.ticks + pt - ClientEvents.reloadStart) / type.reloadTicks, 0, 1);
            g.fill(cx - 31, cy + 18, cx + 31, cy + 23, 0xA0000000);
            g.fill(cx - 30, cy + 19, cx - 30 + (int) (60 * p), cy + 22, 0xFFFFD060);
            g.drawCenteredString(font, Component.translatable("hud.tacguns.reloading"), cx, cy + 27, 0xFFFFFFFF);
        }
    }
}
