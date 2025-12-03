"""
PIB Alert System
Sends email alerts to PIB officers when negative news is detected
"""
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from typing import Optional, Dict, Any
from .config import settings
from .database import get_database, PIBAlert

logger = logging.getLogger(__name__)


def send_pib_alert(
    article_title: str,
    article_summary: str,
    article_link: str,
    language: str,
    sentiment_score: float,
    article_id: str,
) -> bool:
    """
    Sends an email alert to the PIB officer if a negative news article is detected.
    
    Args:
        article_title: Title of the article
        article_summary: Summary of the article
        article_link: URL to the article
        language: Language of the article
        sentiment_score: Sentiment confidence score
        article_id: Database ID of the article
        
    Returns:
        bool: True if alert was sent successfully, False otherwise
    """
    try:
        logger.info(f"🚨 PIB Alert triggered for article: {article_id}")
        logger.info(f"   Title: {article_title[:100]}...")
        logger.info(f"   Sentiment Score: {sentiment_score:.2f}")
        logger.info(f"   Language: {language}")
        
        # Create database record first
        db = get_database()
        alert_id = None
        try:
            with db.get_session() as session:
                # Check if alert already exists for this article
                existing_alert = session.query(PIBAlert).filter(
                    PIBAlert.article_id == article_id
                ).first()
                
                if existing_alert:
                    logger.info(f"✓ Alert already exists for article {article_id}, skipping duplicate")
                    return False
                
                # Create new alert record
                alert = PIBAlert(
                    article_id=article_id,
                    title=article_title,
                    summary=article_summary,
                    link=article_link,
                    language=language,
                    sentiment_score=sentiment_score,
                    is_reviewed=False,
                    email_sent=False,
                )
                session.add(alert)
                session.commit()
                alert_id = alert.id
                logger.info(f"✓ PIB Alert record created in database: {alert_id}")
        except Exception as db_error:
            logger.warning(f"⚠ Could not save alert to database: {db_error}")
            logger.info("  Continuing with email notification...")
        
        # Send email if SMTP is configured
        if settings.SMTP_ENABLED:
            logger.info(f"📧 Attempting to send email alert to {settings.PIB_ALERT_EMAIL}...")
            success = _send_email_notification(
                article_title,
                article_summary,
                article_link,
                language,
                sentiment_score
            )
            
            # Update email sent status
            if alert_id:
                try:
                    with db.get_session() as session:
                        alert = session.query(PIBAlert).filter(PIBAlert.id == alert_id).first()
                        if alert:
                            alert.email_sent = success
                            if success:
                                alert.email_sent_at = datetime.utcnow()
                            session.commit()
                except Exception as e:
                    logger.warning(f"⚠ Could not update email status in database: {e}")
            
            if success:
                logger.info(f"✓ Email alert sent successfully to {settings.PIB_ALERT_EMAIL}")
            else:
                logger.warning(f"✗ Failed to send email alert")
            
            return success
        else:
            logger.info("⚠ SMTP is disabled, email not sent")
            return alert_id is not None  # Success if database record was created
            
    except Exception as e:
        logger.exception(f"✗ Failed to create PIB alert: {e}")
        return False


def _send_email_notification(
    article_title: str,
    article_summary: str,
    article_link: str,
    language: str,
    sentiment_score: float,
) -> bool:
    """
    Internal function to send email notification via Gmail SMTP
    
    Returns:
        bool: True if email sent successfully, False otherwise
    """
    try:
        # Validate SMTP configuration
        if not settings.SMTP_USERNAME or not settings.SMTP_PASSWORD:
            logger.error("✗ SMTP credentials not configured. Please set SMTP_USERNAME and SMTP_PASSWORD in .env")
            logger.error("   For Gmail: Use your Gmail address and an App Password (not your regular password)")
            logger.error("   Generate App Password at: https://myaccount.google.com/apppasswords")
            return False
        
        # Create email message
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"🚨 PIB Alert: Negative News Detected - {article_title[:50]}..."
        msg['From'] = settings.SMTP_FROM_EMAIL
        msg['To'] = settings.PIB_ALERT_EMAIL
        
        logger.info(f"   From: {settings.SMTP_FROM_EMAIL}")
        logger.info(f"   To: {settings.PIB_ALERT_EMAIL}")
        logger.info(f"   SMTP Server: {settings.SMTP_SERVER}:{settings.SMTP_PORT}")
        
        # Create email body
        text_body = f"""
A news article with negative sentiment has been detected.

📰 Title: {article_title}
🗞️ Summary: {article_summary or 'N/A'}
🌐 Link: {article_link}
🗣️ Language: {language}
😠 Sentiment Score: {sentiment_score:.2f}

Please review and take appropriate action.

- NewsScope Alert System
        """
        
        html_body = f"""
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; background-color: #f9f9f9; }}
        .header {{ background-color: #dc2626; color: white; padding: 20px; border-radius: 5px 5px 0 0; }}
        .content {{ background-color: white; padding: 20px; border-radius: 0 0 5px 5px; }}
        .alert-item {{ margin: 10px 0; padding: 10px; background-color: #fef2f2; border-left: 4px solid #dc2626; }}
        .label {{ font-weight: bold; color: #555; }}
        .footer {{ margin-top: 20px; text-align: center; color: #888; font-size: 12px; }}
        .button {{ display: inline-block; padding: 10px 20px; background-color: #2563eb; color: white; text-decoration: none; border-radius: 5px; margin-top: 15px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2 style="margin:0;">🚨 PIB Alert: Negative News Detected</h2>
        </div>
        <div class="content">
            <p>A news article with <strong>negative sentiment</strong> has been detected by NewsScope.</p>
            
            <div class="alert-item">
                <p><span class="label">📰 Title:</span><br>{article_title}</p>
            </div>
            
            <div class="alert-item">
                <p><span class="label">🗞️ Summary:</span><br>{article_summary or 'N/A'}</p>
            </div>
            
            <div class="alert-item">
                <p><span class="label">🌐 Link:</span><br><a href="{article_link}" target="_blank">{article_link}</a></p>
            </div>
            
            <div class="alert-item">
                <p><span class="label">🗣️ Language:</span> {language}</p>
            </div>
            
            <div class="alert-item">
                <p><span class="label">😠 Sentiment Score:</span> {sentiment_score:.2f} (Negative)</p>
            </div>
            
            <p style="margin-top: 20px;">Please review this article and take appropriate action if necessary.</p>
            
            <a href="{settings.FRONTEND_URL}/pib-alerts" class="button">View All Alerts</a>
        </div>
        <div class="footer">
            <p>This is an automated alert from NewsScope PIB Alert System</p>
            <p>© {datetime.now().year} NewsScope India</p>
        </div>
    </div>
</body>
</html>
        """
        
        # Attach both plain text and HTML versions
        part1 = MIMEText(text_body, 'plain')
        part2 = MIMEText(html_body, 'html')
        msg.attach(part1)
        msg.attach(part2)
        
        # Send email via Gmail SMTP
        logger.info(f"   Connecting to Gmail SMTP server...")
        
        with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT, timeout=30) as server:
            server.set_debuglevel(0)  # Set to 1 for detailed SMTP debugging
            
            if settings.SMTP_USE_TLS:
                logger.info(f"   Starting TLS encryption...")
                server.starttls()
            
            logger.info(f"   Authenticating with Gmail...")
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            
            logger.info(f"   Sending email message...")
            server.send_message(msg)
        
        logger.info("✓ PIB alert email sent successfully via Gmail SMTP")
        return True
        
    except smtplib.SMTPAuthenticationError as e:
        logger.error(f"✗ Gmail SMTP Authentication Failed: {e}")
        logger.error("   Please check:")
        logger.error("   1. SMTP_USERNAME is your full Gmail address")
        logger.error("   2. SMTP_PASSWORD is an App Password (not your regular Gmail password)")
        logger.error("   3. Generate App Password at: https://myaccount.google.com/apppasswords")
        logger.error("   4. 2-Step Verification must be enabled on your Google account")
        return False
    except smtplib.SMTPException as e:
        logger.error(f"✗ SMTP Error: {e}")
        return False
    except Exception as e:
        logger.exception(f"✗ Failed to send PIB alert email: {e}")
        return False


def create_alert_record(
    article_id: str,
    article_title: str,
    article_summary: str,
    article_link: str,
    language: str,
    sentiment_score: float,
) -> Optional[str]:
    """
    Create a PIB alert record in the database without sending email
    
    Returns:
        str: Alert ID if created successfully, None otherwise
    """
    try:
        db = get_database()
        with db.get_session() as session:
            # Check if alert already exists
            existing_alert = session.query(PIBAlert).filter(
                PIBAlert.article_id == article_id
            ).first()
            
            if existing_alert:
                logger.info(f"Alert already exists for article {article_id}")
                return existing_alert.id
            
            # Create new alert
            alert = PIBAlert(
                article_id=article_id,
                title=article_title,
                summary=article_summary,
                link=article_link,
                language=language,
                sentiment_score=sentiment_score,
                is_reviewed=False,
                email_sent=False,
            )
            session.add(alert)
            session.commit()
            logger.info(f"PIB Alert record created: {alert.id}")
            return alert.id
            
    except Exception as e:
        logger.exception(f"Failed to create PIB alert record: {e}")
        return None


def get_unread_alert_count() -> int:
    """
    Get count of unreviewed PIB alerts
    
    Returns:
        int: Number of unreviewed alerts
    """
    try:
        db = get_database()
        with db.get_session() as session:
            count = session.query(PIBAlert).filter(
                PIBAlert.is_reviewed == False
            ).count()
            return count
    except Exception as e:
        logger.exception(f"Failed to get unread alert count: {e}")
        return 0
