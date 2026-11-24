package com.group_finity.mascot;

import java.io.File;
import java.io.RandomAccessFile;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;

public class SingleInstance {
    private static RandomAccessFile raf;
    private static FileChannel channel;
    private static FileLock lock;

    public static boolean acquire() {
        try {
            File f = new File(System.getProperty("java.io.tmpdir"), "DesktopPet_single_instance.lock");
            raf = new RandomAccessFile(f, "rw");
            channel = raf.getChannel();
            lock = channel.tryLock();
            if (lock == null) {
                try { channel.close(); } catch (Exception ignore) { }
                return false;
            }
            return true;
        } catch (Exception e) {
            return true;
        }
    }
}