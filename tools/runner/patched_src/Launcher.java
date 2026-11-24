package com.group_finity.mascot;

public class Launcher {
    public static void main(String[] args) {
        if (!SingleInstance.acquire()) {
            System.exit(0);
        }
        Main.main();
    }
}