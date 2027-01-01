#include "backend.h"
#include <QCoreApplication>
#include <QDir>
#include <QFile>
#include <QJsonDocument>
#include <QUrl>

QString Backend::worker() {
    auto dir = QDir(QCoreApplication::applicationDirPath());
    const auto local = dir.absoluteFilePath("../dotkeep.py");
    return QFile::exists(local) ? local : dir.absoluteFilePath("../share/dotkeep/dotkeep.py");
}

Backend::Backend(QObject *parent) : QObject(parent) {
    connect(&m_process, &QProcess::finished, this, [this](int code, QProcess::ExitStatus status) {
        complete(status == QProcess::NormalExit ? code : 1);
    });
    connect(&m_process, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart)
            complete(1);
    });
}

void Backend::refresh() {
    run("status", {}, false, {}, {});
}

void Backend::run(const QString &action, const QString &repo, bool option, const QString &key,
                  const QString &snapshot) {
    if (busy())
        return;
    m_locker = std::make_unique<QEventLoopLocker>();
    m_action = action;
    emit changed();
    QStringList args{worker(), action, "--json", "--key-stdin"};
    if (!repo.isEmpty())
        args << "--repo" << repo;
    if (option)
        args << (action == "backup" ? "--create" : action == "apps" ? "--full" : "--hardware");
    if (action == "apply")
        args << "--yes" << "--snapshot" << snapshot;
    m_process.start("/usr/bin/python3", args);
    m_process.write(key.toUtf8() + "\n");
    m_process.closeWriteChannel();
}

void Backend::complete(int code) {
    const QString action = m_action;
    auto result = QJsonDocument::fromJson(m_process.readAllStandardOutput()).toVariant().toMap();
    QString error = QString::fromUtf8(m_process.readAllStandardError()).trimmed();
    if (!code && !result.isEmpty()) {
        error.clear();
        if (action == "status") {
            m_desktop = result;
            const auto image = result.value("background").toString();
            if (!image.isEmpty() && !image.endsWith(".mp4") && !image.endsWith(".webm"))
                m_desktop.insert("image", QUrl::fromLocalFile(image));
        }
    } else if (error.isEmpty()) {
        error = m_process.errorString();
    }
    auto locker = std::move(m_locker);
    emit changed();
    emit finished(action, result, error);
}

QString Backend::recoveryKey() const {
    QFile file(m_desktop.value("keyPath").toString());
    return file.open(QIODevice::ReadOnly) ? QString::fromUtf8(file.readLine()).trimmed() : QString();
}

bool Backend::install() {
    return QProcess::startDetached("xdg-terminal-exec", {"--hold", "--", "/usr/bin/python3", worker(), "install"});
}
