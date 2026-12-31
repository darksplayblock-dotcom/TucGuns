package com.tacguns;

import com.tacguns.net.Network;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.RegistryObject;

import java.util.EnumMap;
import java.util.HashMap;
import java.util.Map;

@Mod(TacGuns.MODID)
public class TacGuns {
    public static final String MODID = "tacguns";

    private static final DeferredRegister<Item> ITEMS = DeferredRegister.create(ForgeRegistries.ITEMS, MODID);
    private static final DeferredRegister<SoundEvent> SOUNDS =
            DeferredRegister.create(ForgeRegistries.SOUND_EVENTS, MODID);
    private static final DeferredRegister<CreativeModeTab> TABS =
            DeferredRegister.create(Registries.CREATIVE_MODE_TAB, MODID);

    public static final Map<GunType, RegistryObject<Item>> GUNS = new EnumMap<>(GunType.class);
    public static final Map<AmmoType, RegistryObject<Item>> AMMO = new EnumMap<>(AmmoType.class);
    private static final Map<String, RegistryObject<SoundEvent>> SOUND_MAP = new HashMap<>();

    static {
        for (AmmoType a : AmmoType.values()) {
            AMMO.put(a, ITEMS.register(a.id, () -> new AmmoItem(a)));
        }
        for (GunType g : GunType.values()) {
            GUNS.put(g, ITEMS.register(g.id, () -> new GunItem(g)));
            sound("shot_" + g.id);
        }
        for (String s : new String[]{"mag_out", "mag_in", "bolt", "pump", "shell_in", "empty", "casing", "hit"}) {
            sound(s);
        }
        TABS.register("main", () -> CreativeModeTab.builder()
                .title(Component.translatable("itemGroup.tacguns"))
                .icon(() -> new ItemStack(GUNS.get(GunType.AK47).get()))
                .displayItems((params, output) -> {
                    for (GunType g : GunType.values()) {
                        ItemStack stack = new ItemStack(GUNS.get(g).get());
                        GunItem.setAmmo(stack, g.magSize);
                        output.accept(stack);
                    }
                    for (AmmoType a : AmmoType.values()) {
                        output.accept(AMMO.get(a).get());
                    }
                })
                .build());
    }

    private static void sound(String name) {
        SOUND_MAP.put(name, SOUNDS.register(name,
                () -> SoundEvent.createVariableRangeEvent(new ResourceLocation(MODID, name))));
    }

    public static SoundEvent getSound(String name) {
        return SOUND_MAP.get(name).get();
    }

    public TacGuns() {
        IEventBus bus = FMLJavaModLoadingContext.get().getModEventBus();
        ITEMS.register(bus);
        SOUNDS.register(bus);
        TABS.register(bus);
        Network.register();
    }
}
