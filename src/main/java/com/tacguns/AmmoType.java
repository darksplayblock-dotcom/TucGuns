package com.tacguns;

public enum AmmoType {
    MM9("ammo_9mm"), ACP45("ammo_45acp"), AE50("ammo_50ae"), MAG357("ammo_357"), MM57("ammo_57"),
    MM556("ammo_556"), MM762X39("ammo_762x39"), MM762X51("ammo_762x51"), LAPUA338("ammo_338"),
    GAUGE12("ammo_12gauge");

    public final String id;

    AmmoType(String id) {
        this.id = id;
    }
}
