package com.tacguns;

import com.tacguns.client.ClientExtensions;
import net.minecraft.world.item.Item;
import net.minecraftforge.client.extensions.common.IClientItemExtensions;

import java.util.function.Consumer;

public class AmmoItem extends Item {
    public final AmmoType type;

    public AmmoItem(AmmoType type) {
        super(new Item.Properties().stacksTo(64));
        this.type = type;
    }

    @Override
    public void initializeClient(Consumer<IClientItemExtensions> consumer) {
        consumer.accept(ClientExtensions.ammo());
    }
}
