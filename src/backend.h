#pragma once
#include <QEventLoopLocker>
#include <QProcess>
#include <QVariantMap>
#include <memory>

class Backend : public QObject {
    Q_OBJECT
    Q_PROPERTY(QVariantMap desktop READ desktop NOTIFY changed)
    Q_PROPERTY(bool busy READ busy NOTIFY changed)
public:
    explicit Backend(QObject *parent = nullptr);
    static QString worker();
    QVariantMap desktop() const { return m_desktop; }
    bool busy() const { return bool(m_locker); }
    Q_INVOKABLE void run(const QString &action, const QString &repo, bool option,
                         const QString &key, const QString &snapshot);
    Q_INVOKABLE void refresh();
    Q_INVOKABLE QString recoveryKey() const;
    Q_INVOKABLE bool install();
signals:
    void changed();
    void finished(QString action, QVariantMap result, QString error);
private:
    void complete(int code);
    QProcess m_process;
    QString m_action;
    QVariantMap m_desktop;
    std::unique_ptr<QEventLoopLocker> m_locker;
};
