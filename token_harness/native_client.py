"""Build the optional local hook transport from fixed, packaged C source."""
import os
from pathlib import Path
import subprocess
import tempfile

CLIENT = rb"""
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdint.h>
#include <arpa/inet.h>
#include <signal.h>
#include <string.h>
#include <spawn.h>
#include <fcntl.h>

#define MAX_EVENT (2*1024*1024)
static unsigned char buf[MAX_EVENT+6];

static int flag(const char *key, const char *value) {
    const char *v = getenv(key);
    return v && !strcmp(v,value);
}
static int sendall(int fd, const unsigned char *p, size_t n) {
    while (n) {
        ssize_t k = write(fd,p,n);
        if (k<=0) return 0;
        n-=k; p+=k;
    }
    return 1;
}
/* Start the isolated peer alongside the cold Python call. On systems
 * without atomic descriptor isolation, retain the Python launcher. */
static int start_peer(char **args, int n, char *path) {
#if defined(__APPLE__) && defined(POSIX_SPAWN_CLOEXEC_DEFAULT) && defined(POSIX_SPAWN_SETSID)
    extern char **environ;
    static const char *keys[]={"HOME=","TMPDIR=","TMP=","TEMP=",
        "TIKTOKEN_CACHE_DIR=","DATA_GYM_CACHE_DIR=",NULL};
    char *env[sizeof(keys)/sizeof(keys[0])]={0};
    size_t count=0;
    for (int i=0; keys[i]; i++) {
        for (char **v=environ; *v; v++) {
            if (!strncmp(*v,keys[i],strlen(keys[i]))) {
                env[count++]=*v;
                break;
            }
        }
    }
    posix_spawnattr_t attr;
    posix_spawn_file_actions_t actions;
    if (posix_spawnattr_init(&attr)) return 0;
    if (posix_spawn_file_actions_init(&actions)) {
        posix_spawnattr_destroy(&attr);
        return 0;
    }
    pid_t pid;
    args[n]="--worker";
    args[n+1]=path;
    int ok=!posix_spawnattr_setflags(&attr,POSIX_SPAWN_CLOEXEC_DEFAULT|POSIX_SPAWN_SETSID)
        && !posix_spawn_file_actions_addopen(&actions,0,"/dev/null",O_RDONLY,0)
        && !posix_spawn_file_actions_addopen(&actions,1,"/dev/null",O_WRONLY,0)
        && !posix_spawn_file_actions_addopen(&actions,2,"/dev/null",O_WRONLY,0)
        && !posix_spawn(&pid,args[0],&actions,&attr,args,env);
    args[n]=args[n+1]=NULL;
    posix_spawn_file_actions_destroy(&actions);
    posix_spawnattr_destroy(&attr);
    return ok;
#else
    return 0;
#endif
}
int main(int argc, char **argv) {
    if (argc<9) return 0;
    const char *raw = getenv("TOKEN_USE_HARNESS_RAW");
    if ((raw && *raw) || flag("DOBI_SAVE_ADAPTIVE","0")) return 0;
    struct sockaddr_un addr = {0};
    addr.sun_family=AF_UNIX;
    const char *path=argv[1];
    if (*path!='/' || strlen(path)>=sizeof(addr.sun_path)) return 0;
    strcpy(addr.sun_path,path);
    char dir[sizeof(addr.sun_path)];
    strcpy(dir,path);
    *strrchr(dir,'/')=0;
    struct stat st;
    int priv=!lstat(dir,&st) && S_ISDIR(st.st_mode) &&
        st.st_uid==getuid() && !(st.st_mode&077);
    int fd=socket(AF_UNIX,SOCK_STREAM,0);
    if (!priv || fd<0 || lstat(path,&st) || !S_ISSOCK(st.st_mode) ||
        st.st_uid!=getuid() || connect(fd,(struct sockaddr *)&addr,sizeof(addr))) {
        if (fd>=0) close(fd);
        char **args=calloc(argc+1,sizeof(char *));
        if (!args) return 0;
        memcpy(args,argv+2,(argc-2)*sizeof(char *));
        if (priv && !start_peer(args,argc-2,argv[1])) args[argc-2]="--start-worker";
        execv(args[0],args);
        return 0;
    }
    signal(SIGPIPE,SIG_IGN);
    alarm(4);
    size_t len=0;
    while (len<=MAX_EVENT) {
        ssize_t n=read(0,buf+5+len,MAX_EVENT+1-len);
        if (n<0) return 0;
        if (!n) break;
        len+=n;
    }
    if (len>MAX_EVENT) return 0;
    buf[0]=flag("DOBI_SAVE_AUTO","0") | (flag("TOKEN_USE_HARNESS_DISPLAY","1")<<1);
    uint32_t size=htonl(len);
    memcpy(buf+1,&size,4);
    if (!sendall(fd,buf,len+5)) return 0;
    len=0;
    while (len<=MAX_EVENT+4) {
        ssize_t n=read(fd,buf+len,sizeof(buf)-len);
        if (n<0) return 0;
        if (!n) break;
        len+=n;
    }
    if (len>=4 && len<=MAX_EVENT+4) {
        memcpy(&size,buf,4);
        if (ntohl(size)==len-4) sendall(1,buf+4,len-4);
    }
    return 0;
}
"""


def build_client():
    with tempfile.TemporaryDirectory() as td:
        target = Path(td) / "hook-client"
        subprocess.run(["/usr/bin/cc", "-x", "c", "-O2", "-Wall", "-Werror",
                        "-o", str(target), "-"], check=True, input=CLIENT, cwd=td,
                       env={"PATH": os.defpath}, timeout=45)
        return target.read_bytes()
