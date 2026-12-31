package com.tacguns;

import com.tacguns.client.ClientExtensions;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.client.extensions.common.IClientItemExtensions;

import javax.annotation.Nullable;
import java.util.List;
import java.util.function.Consumer;

public class GunItem extends Item {
    public static final String AMMO = "Ammo";
    public static final String RELOAD_END = "ReloadEnd";
    public static final String RELOAD_SEQ = "ReloadSeq";
    public static final String SEMI = "Semi";

    public final GunType type;

    public GunItem(GunType type) {
        super(new Item.Properties().stacksTo(1));
        this.type = type;
    }

    public static int getAmmo(ItemStack stack) {
        CompoundTag tag = stack.getTag();
        return tag == null ? 0 : tag.getInt(AMMO);
    }

    public static void setAmmo(ItemStack stack, int ammo) {
        stack.getOrCreateTag().putInt(AMMO, ammo);
    }

    public static boolean isReloading(ItemStack stack) {
        return stack.hasTag() && stack.getTag().contains(RELOAD_END);
    }

    public static boolean isSemi(ItemStack stack) {
        return stack.hasTag() && stack.getTag().getBoolean(SEMI);
    }

    @Override
    public void inventoryTick(ItemStack stack, Level level, Entity entity, int slot, boolean selected) {
        if (!level.isClientSide && isReloading(stack) && entity instanceof ServerPlayer player) {
            GunLogic.tickReload(player, stack, this.type, selected && player.getMainHandItem() == stack);
        }
    }

    // Оружие не должно ломать блоки, бить "кулаком" и махать рукой
    @Override
    public boolean canAttackBlock(BlockState state, Level level, BlockPos pos, Player player) {
        return false;
    }

    @Override
    public boolean onLeftClickEntity(ItemStack stack, Player player, Entity entity) {
        return true;
    }

    @Override
    public boolean onEntitySwing(ItemStack stack, LivingEntity entity) {
        return true;
    }

    @Override
    public boolean shouldCauseReequipAnimation(ItemStack oldStack, ItemStack newStack, boolean slotChanged) {
        return slotChanged || oldStack.getItem() != newStack.getItem();
    }

    @Override
    public boolean shouldCauseBlockBreakReset(ItemStack oldStack, ItemStack newStack) {
        return oldStack.getItem() != newStack.getItem();
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level, List<Component> list, TooltipFlag flag) {
        String dmg = type.pellets > 1 ? type.damage + " × " + type.pellets : String.valueOf(type.damage);
        list.add(Component.translatable("tooltip.tacguns.ammo", getAmmo(stack), type.magSize)
                .withStyle(ChatFormatting.GOLD));
        list.add(Component.translatable("tooltip.tacguns.damage", dmg).withStyle(ChatFormatting.GRAY));
        list.add(Component.translatable("tooltip.tacguns.type",
                        Component.translatable("item.tacguns." + type.ammo.id))
                .withStyle(ChatFormatting.DARK_GRAY));
    }

    @Override
    public void initializeClient(Consumer<IClientItemExtensions> consumer) {
        consumer.accept(ClientExtensions.gun());
    }
}
